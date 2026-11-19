# Technical Specification — banking77-cascade

Companion to `PRD.md`. Describes *how* to build it. If this document and the PRD disagree, the PRD wins; record the resolution in `DECISIONS.md`.

---

## 1. Architecture

```text
                 ┌──────────────────────────────────────────────────────────────┐
 message ──► preprocess ──► System 1 (DistilBERT) ──► logits                     │
                                                    │                            │
                                     temperature scaling (T)                      │
                                                    ▼                            │
                              features: max_prob, margin, entropy, top-k          │
                                                    ▼                            │
                                   conf ≥ τ  (and margin ≥ m) ?                   │
                         yes ┌──────────────────┴──────────────┐ no               │
                             ▼                                 ▼                  │
                    ACCEPT S1 label              System 2: LLM (candidate-restricted,
                                                  JSON schema, cached, n=1 or 3)  │
                                                               ▼                  │
                                              valid + trusted + not none_of_these?│
                                          yes ┌────────────┴────────────┐ no      │
                                              ▼                         ▼         │
                                      ACCEPT LLM label          HUMAN QUEUE       │
                                              │                 (deferred)        │
                                              ▼                                   │
                                   buffer (all escalated items) ──► selection ──► retrain S1
                                                                                  │ (Train + selected)
                                                                     refit T, re-pick τ on Calibration
                 └──────────────────────────────────────────────────────────────┘
```

## 2. Tech stack

| Concern | Choice |
|---|---|
| Language | Python 3.11 |
| ML | PyTorch, Hugging Face `transformers`, `datasets`, `evaluate` (optional), scikit-learn |
| Data | pandas, pyarrow (parquet) |
| LLM | Ollama (`qwen2.5:7b-instruct` default, `qwen2.5:3b-instruct` fallback) via HTTP; OpenAI-compatible client for APIs |
| Validation | pydantic v2 |
| Config | YAML + pydantic settings model |
| CLI | typer |
| Storage | SQLite (buffer, human queue, run log), parquet (splits, predictions), JSON cache for LLM |
| Plots | matplotlib |
| Demo | Streamlit |
| Tests | pytest |
| Lint/format | ruff |

## 3. Repository layout

```text
banking77-cascade/
├── CLAUDE.md
├── README.md
├── requirements.txt
├── pyproject.toml              # ruff + pytest config, package metadata
├── config/
│   ├── default.yaml
│   └── low_resource.yaml       # overrides: initial_train_frac etc.
├── docs/                       # PRD, spec, experiments, prompt, tasks, decisions, report outline
├── src/cascade/
│   ├── __init__.py
│   ├── config.py               # pydantic Settings, load_config(path, overrides)
│   ├── utils.py                # seeding, timing, run_id, logging, hashing
│   ├── data/
│   │   ├── load.py             # load_banking77() with fallback
│   │   ├── splits.py           # make_splits(), save/load, leakage assertions
│   │   └── labels.py           # id2label, label2id, descriptions
│   ├── models/
│   │   ├── base.py             # Classifier protocol: fit, predict_logits, save, load
│   │   ├── tfidf.py
│   │   └── transformer.py      # DistilBERT fine-tune + inference
│   ├── uncertainty/
│   │   ├── features.py         # max_prob, margin, entropy, topk
│   │   └── calibration.py      # TemperatureScaler, ece(), reliability_bins()
│   ├── routing/
│   │   ├── thresholds.py       # sweep_thresholds(), pick_tau()
│   │   └── router.py           # Router.decide(features) -> Route
│   ├── llm/
│   │   ├── client.py           # LLMClient protocol, OllamaClient, OpenAICompatClient
│   │   ├── prompt.py           # build_prompt(text, candidates, examples)
│   │   ├── schema.py           # LLMAnswer pydantic model
│   │   ├── cache.py            # disk cache keyed by sha256(prompt+model+params)
│   │   └── system2.py          # classify(text, candidates) -> S2Result (validation, retry, self-consistency)
│   ├── pipeline/
│   │   └── cascade.py          # Cascade.process(texts) -> list[Decision]
│   ├── loop/
│   │   ├── buffer.py           # SQLite buffer + human queue
│   │   ├── selection.py        # select_cases()
│   │   └── rounds.py           # run_rounds()
│   ├── eval/
│   │   ├── metrics.py
│   │   ├── baselines.py        # A–G
│   │   └── plots.py
│   └── cli.py                  # typer app
├── app/
│   └── streamlit_app.py
├── tests/
│   ├── test_features.py
│   ├── test_calibration.py
│   ├── test_thresholds.py
│   ├── test_selection.py
│   ├── test_schema.py
│   └── test_splits_no_leakage.py
├── data/          # gitignored: raw/, splits/
├── artifacts/     # gitignored: models/, llm_cache/, buffer.sqlite
└── results/       # per-run folders: config.yaml, metrics.json, *.csv, plots/*.png
```

## 4. Data

### 4.1 Loading
```python
def load_banking77() -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Return (train_df, test_df, label_names). Columns: id, text, label (int)."""
```
Order of attempts:
1. `datasets.load_dataset("PolyAI/banking77")`
2. `datasets.load_dataset("PolyAI/banking77", revision="refs/convert/parquet")`
3. `datasets.load_dataset("mteb/banking77")` (check column names; map label text → id)

Assert: 10,003 train rows, 3,080 test rows, 77 labels. Assign a stable `id` (`train_00001`, `test_00001`).

### 4.2 Splits
- Official test → **test** (3,080).
- Official train (10,003) → stratified by label with `seed`:
  - **train** = `train_frac` (default 0.60)
  - **calib** = `calib_frac` (default 0.15)
  - **stream** = remainder (≈ 0.25)
- Low-resource start: `initial_train_frac` (e.g. 0.30 of the train split) — the unused part of train is dropped (not moved to stream) so that results are comparable.
- Stream is shuffled and cut into `rounds` equal chunks.
- `assert_disjoint(splits)` checks IDs; called at load time and before every training run.

### 4.3 Label descriptions
`labels.py` builds a human-readable description per label: replace `_` with space, plus an optional hand-written one-line description in `data/label_descriptions.yaml` (P1; start with the automatic version). Also stores 2 example utterances per label taken from **train** only (used as few-shot examples in the prompt).

## 5. System 1

### 5.1 TF-IDF baseline
`TfidfVectorizer(ngram_range=(1,2), min_df=2, sublinear_tf=True)` + `LogisticRegression(C=10, max_iter=2000)`. Logits = `decision_function` output (treated as logits for calibration).

### 5.2 DistilBERT
| Param | Default |
|---|---|
| model | `distilbert-base-uncased` |
| max_length | 64 (messages are short) |
| epochs | 5 |
| lr | 5e-5, linear decay, warmup 10 % |
| batch size | 32 |
| weight decay | 0.01 |
| early stopping | on calib **loss** is NOT allowed (calib is reserved) → use a 10 % slice of *train* as dev for early stopping |
| seed | from config |

Interface:
```python
class Classifier(Protocol):
    def fit(self, texts: list[str], labels: list[int]) -> None: ...
    def predict_logits(self, texts: list[str]) -> np.ndarray: ...  # (N, 77)
    def save(self, path: Path) -> None: ...
    @classmethod
    def load(cls, path: Path) -> "Classifier": ...
```

## 6. Uncertainty & calibration

### 6.1 Features
```python
p = softmax(logits / T)
max_prob = p.max(1)
top2 = np.sort(p, 1)[:, -2:]
margin = top2[:, 1] - top2[:, 0]
entropy = -(p * np.log(p + 1e-12)).sum(1)  # optionally normalise by log(77)
topk_labels = np.argsort(-p, 1)[:, :k]
```

### 6.2 Temperature scaling
- Parameter `log_T` (so T > 0), init T = 1.
- Minimise NLL of `softmax(logits / T)` on **calib** with L-BFGS (PyTorch) or `scipy.optimize.minimize_scalar` on T ∈ [0.05, 10].
- `ece(probs, labels, n_bins=15)`: equal-width bins on max_prob; `Σ |acc_b − conf_b| · n_b / N`.
- Output reliability-diagram data (per-bin conf, acc, count).

## 7. Routing

### 7.1 Threshold sweep
For τ in `np.linspace(0.0, 1.0, 101)` on calib (or test, for *reporting* the curve only):
- coverage(τ) = mean(max_prob ≥ τ)
- selective_acc(τ) = accuracy on items with max_prob ≥ τ

### 7.2 Picking τ (calib only)
Config `routing.mode`:
- `target_escalation`: smallest τ such that escalation rate ≤ `target_escalation_rate` → i.e. τ = quantile of max_prob at `target_escalation_rate`.
- `target_accuracy`: smallest τ such that selective_acc(τ) ≥ `target_selective_accuracy`.

Optional margin rule: escalate also if `margin < routing.min_margin` (default disabled = 0).

### 7.3 Decision object
```python
class Route(str, Enum):
    S1 = "s1"
    LLM = "llm"
    HUMAN = "human"


@dataclass
class Decision:
    id: str
    text: str
    route: Route
    label: int | None  # None if HUMAN
    s1_label: int
    s1_conf: float
    s1_margin: float
    s1_entropy: float
    s1_topk: list[int]
    llm_labels: list[int | None]  # one per sample (self-consistency)
    llm_trusted: bool | None
    llm_rationale: str | None
    latency_ms: float
    est_cost_usd: float
```

## 8. System 2 (LLM)

See `LLM_PROMPT.md` for the prompt and schema.

### 8.1 Client
```python
class LLMClient(Protocol):
    model: str

    def complete_json(
        self, system: str, user: str, schema: dict, temperature: float, seed: int | None
    ) -> tuple[str, dict]:
        """Return (raw_text, meta) where meta has latency_ms, prompt_tokens, completion_tokens."""
```
- `OllamaClient`: POST `http://localhost:11434/api/chat` with `"format": <json schema>`, `"stream": false`, `"options": {"temperature": t, "seed": s}`.
- `OpenAICompatClient`: `/v1/chat/completions` with `response_format` JSON schema when supported, else JSON mode + validation.
- Timeouts (30 s) and one retry on network error.

### 8.2 Validation & trust
1. Parse JSON → `LLMAnswer` (pydantic). `label` must be in the candidate list or `none_of_these`.
2. On failure: one retry with a short "Return valid JSON only" reminder. Still invalid → `None`.
3. Self-consistency (if `llm.n_samples > 1`): sample with `temperature = llm.sc_temperature` (0.7). Majority label; `trusted = count(majority) >= llm.min_agreement` (2 of 3).
4. With n = 1: `trusted = valid and label != none_of_these and confidence != "low"`. (The self-reported confidence is used only as a weak extra filter, never alone.)
5. Not trusted or `none_of_these` → HUMAN.

### 8.3 Cache
`artifacts/llm_cache/<sha256>.json` with request, raw response, parsed answer, meta. Key = sha256(model + system + user + temperature + seed + sample_index). Cache hits report the *original* latency for latency metrics, plus a flag.

### 8.4 Cost estimate
`est_cost = prompt_tokens * price_in + completion_tokens * price_out` using `llm.price_per_1k_input/output` from config (defaults model a cheap API; set to 0 and use latency when fully local). Token counts: from the API meta, or `len(text)/4` estimate if unavailable (flagged).

## 9. Learning loop

### 9.1 Buffer schema (SQLite `artifacts/buffer.sqlite`)
```sql
CREATE TABLE escalations (
  id TEXT, round INTEGER, text TEXT,
  s1_label INTEGER, s1_conf REAL, s1_margin REAL, s1_entropy REAL, s1_topk TEXT,
  llm_label INTEGER, llm_labels TEXT, llm_valid INTEGER, llm_trusted INTEGER, llm_rationale TEXT,
  route TEXT, gold_label INTEGER,          -- gold only for analysis, never read by selection
  selected INTEGER DEFAULT 0, run_id TEXT,
  PRIMARY KEY (id, run_id)
);
CREATE TABLE human_queue (id TEXT, round INTEGER, text TEXT, reason TEXT, run_id TEXT);
```

### 9.2 Selection
```python
def select_cases(rows, min_margin_sel=0.2, per_class_cap=30, label_source="llm") -> list[Row]:
    # eligible: route == LLM, llm_valid, llm_trusted, llm_label is not None
    # informative: llm_label != s1_label OR s1_margin < min_margin_sel
    # cap per (training) label, prefer lowest s1_conf
    # label_source="gold" for Experiment G (uses gold_label instead of llm_label)
```
`selection.py` must not access `gold_label` unless `label_source == "gold"` (unit-tested).

### 9.3 Rounds
```text
round 0: train S1 on Train → fit T, pick τ on Calib → evaluate on Test → save
for r in 1..R:
    decisions = cascade.process(stream_chunk[r])
    buffer.add(escalated decisions)
    selected += select_cases(buffer rows of round r)
    retrain S1 from the base checkpoint on Train + selected (all rounds so far)
    refit T, re-pick τ on Calib
    evaluate full cascade on Test (LLM cache keeps this cheap) → save metrics_round_r
```
Retrain from the pretrained checkpoint each round (not continued fine-tuning) to avoid compounding drift; record this in DECISIONS.md if changed.

## 10. Evaluation

Implemented in `eval/`. Definitions in `EXPERIMENTS.md`. Every run writes:
```text
results/<run_id>/
  config.yaml, git_hash.txt
  predictions_test.parquet        # one row per test item with full Decision fields + gold
  metrics.json                    # all scalar metrics
  threshold_sweep.csv
  reliability_before.csv / reliability_after.csv
  rounds.csv                      # per-round metrics
  plots/*.png
```

## 11. CLI

```bash
python -m cascade.cli prepare-data      --config config/default.yaml
python -m cascade.cli train-s1          --config ... --model tfidf|distilbert
python -m cascade.cli calibrate         --config ...
python -m cascade.cli llm-probe         --config ... --n 200        # day-2 go/no-go
python -m cascade.cli run-static        --config ...                # baselines A–E
python -m cascade.cli run-rounds        --config ... [--label-source llm|gold]
python -m cascade.cli plots             --run results/<run_id>
python -m cascade.cli predict "my card hasn't arrived yet"
streamlit run app/streamlit_app.py
```

## 12. Testing

| Test | Checks |
|---|---|
| `test_features` | margin/entropy on hand-made distributions |
| `test_calibration` | T > 1 reduces ECE on synthetic over-confident logits; ece() on known example |
| `test_thresholds` | pick_tau returns correct quantile; selective accuracy monotonic on toy data |
| `test_selection` | gold labels never read when label_source="llm"; caps respected |
| `test_schema` | invalid labels/JSON rejected; `none_of_these` routes to HUMAN |
| `test_splits_no_leakage` | train/calib/stream/test IDs disjoint; selected IDs ⊂ stream |

## 13. Performance budget

| Step | Expected |
|---|---|
| DistilBERT fine-tune, 6k examples, 5 epochs, T4 | ~5–10 min |
| S1 inference, CPU, batch 1 | ~10–30 ms |
| Ollama 7B, short JSON answer, laptop | ~0.5–3 s per call |
| LLM-only baseline on 3,080 test items | ~1–3 h locally once, then cached |
| Cascade on test at 20–30 % escalation | ~600–900 LLM calls (cached after first run) |
