# System 2 Prompt & Output Contract

Version: v1. Any change to the prompt bumps the version (stored in config as `llm.prompt_version`, part of the cache key) and is logged in `DECISIONS.md`. Prompt development uses **Calibration** items only.

## 1. Output schema

```json
{
  "type": "object",
  "properties": {
    "label": { "type": "string", "enum": ["<candidate_1>", "...", "<candidate_k>", "none_of_these"] },
    "confidence": { "type": "string", "enum": ["high", "medium", "low"] },
    "rationale": { "type": "string", "maxLength": 300 }
  },
  "required": ["label", "confidence", "rationale"],
  "additionalProperties": false
}
```
The `enum` is built per request from the candidate list, so constrained decoding (Ollama `format`, OpenAI `response_format`) can only produce valid labels. Validation is still performed in code.

Pydantic model:
```python
class LLMAnswer(BaseModel):
    label: str
    confidence: Literal["high", "medium", "low"]
    rationale: str = Field(max_length=300)
```

## 2. Candidate-restricted mode (default)

### System message
```text
You are an intent classifier for a bank's customer-support system.
Your job is to choose the single intent that best matches the customer's message.
Rules:
- Choose ONLY from the candidate intents provided, or "none_of_these" if none fits.
- Read the whole message; customers may mention several things — pick the main request.
- Answer with JSON only, following the given schema. Keep the rationale to one sentence.
- Use "low" confidence if two candidates fit almost equally well.
```

### User message template
```text
Customer message:
"""{text}"""

Candidate intents:
{for each candidate}
- {label_name}: {description}
  Examples: "{example_1}" | "{example_2}"
{end}
- none_of_these: none of the intents above matches the message.

Return JSON: {"label": ..., "confidence": "high|medium|low", "rationale": ...}
```

- Candidates = S1 top-k labels (k = 5 default), **shuffled** with a fixed seed per item so the LLM is not biased toward S1's top-1 ordering. (Ablation: unshuffled.)
- Examples come from **Train** only.
- `label_name` is the raw BANKING77 label (e.g. `card_arrival`); `description` is the readable form (see `TECHNICAL_SPEC.md` §4.3).

## 3. Full-label mode (baseline B and ablations)

Same system message, but the candidate list is all 77 labels with descriptions and no examples (to keep the prompt short). Schema enum = 77 labels.

## 4. Generation parameters

| Param | n = 1 | Self-consistency (n = 3) |
|---|---|---|
| temperature | 0.0 | 0.7 |
| seed | fixed | seed + sample_index |
| max tokens | 150 | 150 |

## 5. Retry message (on invalid JSON / label)
```text
Your previous answer was not valid. Reply with JSON only, using one of the allowed labels exactly as written.
```
Maximum one retry. Then the item is marked invalid → human queue.

## 6. Trust rule (summary)
- n = 1: trusted ⇔ valid ∧ label ≠ none_of_these ∧ confidence ≠ low
- n = 3: trusted ⇔ majority label appears ≥ 2 times ∧ majority ≠ none_of_these
- Not trusted → HUMAN. Never use self-reported confidence as the only signal when n = 3 is available.

## 7. Example (illustrative)

Message: *"My transfer was cancelled but the money still hasn't come back, and I got a notification saying it was completed."*

S1 top-5 (shuffled): `cancel_transfer`, `failed_transfer`, `transfer_not_received_by_recipient`, `pending_transfer`, `balance_not_updated_after_bank_transfer`

Expected answer shape:
```json
{"label": "failed_transfer", "confidence": "medium", "rationale": "The customer reports a cancelled transfer whose money was not returned."}
```
(Do not treat this as a ground-truth label; it only shows the format.)
