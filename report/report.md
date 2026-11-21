---
title: "A Calibrated System 1 / System 2 Cascade for Banking Intent Classification"
subtitle: "Confidence-based escalation to an LLM, human deferral, and LLM-assisted active learning on BANKING77"
author: "_Team names_"
date: "November 2026"
bibliography: references.bib
---

<!--
Status: draft. Sections 1 and 4 written on 2026-11-20; others are outlines from docs/REPORT_OUTLINE.md.
Never put a Test-set number here that was not produced by a frozen config (EXPERIMENTS.md rule 1).
Build: pandoc report/report.md -o report/report.pdf --citeproc (or -o report.docx)
-->

# 1. Introduction

Customer-support teams at banks receive thousands of short written messages every day — "my card hasn't arrived", "why was I charged a fee?", "I think someone used my card". Before anything else can happen, each message has to be routed to the right workflow, which means recognising the customer's *intent*. Two families of models are available for this task, and both have a clear weakness.

A **small fine-tuned classifier** such as DistilBERT [@sanh2019distilbert] is fast (tens of milliseconds on a CPU), cheap to run and accurate on the bulk of routine messages. But its errors are not random: it is most likely to be wrong on ambiguous messages and on intents that are close to each other, and its raw softmax scores are often poorly calibrated [@guo2017calibration], so it can be confidently wrong. A **large language model (LLM)** can reason about an unusual phrasing and weigh several plausible intents against each other, but it is one to two orders of magnitude slower, costs money (or substantial hardware) per call, and is not necessarily better than a fine-tuned model when asked to choose among dozens of fine-grained labels from scratch — confirmed here: the same 7B model is right on 67 % of Test messages with all 77 intents but on 83 % when choosing among five candidates (Section 6.3).

A natural answer is to combine them, in the spirit of the "System 1 / System 2" distinction of dual-process theory [@kahneman2011thinking]: let the fast model answer when it is sure, and escalate only the hard cases to the slow, deliberate model. If the slow model is also unsure, the message should go to a human rather than be answered automatically. This is an instance of *selective prediction* [@geifman2017selective] and *learning to defer* [@madras2018predict; @mozannar2020consistent], and of the recent family of *LLM cascades and routers* that aim to reduce LLM cost without losing quality [@chen2023frugalgpt; @ong2024routellm].

Making such a cascade work in practice raises three questions that this project studies empirically:

1. **When should the small model escalate?** A confidence threshold is only meaningful if confidence is calibrated. We use temperature scaling [@guo2017calibration], choose the threshold on a held-out calibration split, and compare against escalating on raw (uncalibrated) confidence and against escalating at random.
2. **How should the LLM be used on escalated messages?** Rather than asking the LLM to pick among all 77 intents, we restrict it to the small model's top-5 candidates (plus a "none of these" option), force a JSON answer whose label field can only take those values, validate it, and send untrusted or invalid answers to a simulated human queue.
3. **Can the cascade improve itself?** Escalated messages that the LLM labels confidently are exactly the cases the small model found hard. We select informative ones, add them to the small model's training data, retrain and recalibrate, and repeat for several rounds — an *LLM-assisted active learning* loop [@settles2009active]. The hope is that the small model handles more traffic alone over time, so the cascade calls the LLM less.

We evaluate on **BANKING77** [@casanueva2020efficient], a public dataset of 13,083 customer messages labelled with 77 fine-grained banking intents, which contains a natural mix of easy messages and confusable intent pairs (e.g. `card_arrival` vs `card_delivery_estimate`, `pending_transfer` vs `transfer_not_received_by_recipient`).

**Research question.** *Can a calibrated, confidence-based cascade reach accuracy comparable to the best single system while sending only a small fraction of messages to the LLM, and can selective LLM-assisted retraining reduce LLM usage over time?*

We test five hypotheses (Table 1).

| ID | Hypothesis | Test |
|---|---|---|
| H1 | The cascade's accuracy on automatically decided messages is at least that of the small model alone, with ≤ 30 % of messages escalated. | System A′ vs E |
| H2 | Confidence-based escalation beats random escalation at the same escalation rate. | C vs D/E |
| H3 | Temperature scaling substantially lowers calibration error (ECE) and keeps the threshold stable across rounds; it is not expected to change accuracy much. | ECE before/after; τ per round |
<!-- H3 is kept as pre-registered; Section 6.1 reports the 5- vs 8-epoch contrast (D-009, D-015). -->
| H4 | After several retraining rounds, the small model's coverage at a fixed target accuracy increases. | Rounds 0–4 |
| H5 | Training on LLM labels gives most of the gain of training on ground-truth labels. | F vs G (if completed) |

: Table 1 — Hypotheses. System letters refer to Section 5.

**Contributions.** (i) An end-to-end, reproducible cascade — calibrated small model, threshold routing, candidate-restricted and schema-constrained LLM, and a human fallback — in which every component is configured from one file and every experiment is a single command. (ii) An honest evaluation protocol: thresholds, temperature and prompt are chosen only on a calibration split; messages deferred to humans are never counted as correct; LLM accuracy on escalated messages is always reported, so the LLM is not treated as an oracle. (iii) A selective LLM-assisted retraining loop, with an analysis of how much LLM label noise enters the training data. (iv) A comparison against single-model, LLM-only, random-escalation and uncalibrated-cascade baselines on accuracy, coverage, cost and latency.

The rest of the report is organised as follows. Section 2 reviews related work, Section 3 describes the dataset and splits, Section 4 the method, Section 5 the experimental setup, Section 6 the results and Section 7 an error analysis. Section 8 discusses limitations and Section 9 concludes.

# 2. Related work

**Selective prediction and the reject option.** Allowing a classifier to abstain when it is unsure goes back to Chow's analysis of the error–reject trade-off [@chow1970optimum]. Geifman and El-Yaniv [@geifman2017selective] revisited it for deep networks: thresholding the maximum softmax probability (or another confidence score) yields a *selective classifier*, whose quality is summarised by the risk–coverage curve — error on accepted items as a function of the share of items accepted. Our System 1 routing is exactly such a selective classifier; the difference is that rejected items are not discarded but handed to a second, more expensive classifier, so the relevant curve trades coverage of the cheap model against overall accuracy and cost.

**Learning to defer.** A line of work learns *when* a model should defer to a downstream expert, typically a human, and trains the model and the deferral rule jointly [@madras2018predict; @mozannar2020consistent]. These methods need training data that records the expert's behaviour and change the classifier's training objective. We use a simpler, post-hoc rule — a calibrated confidence threshold for System 1 and a validity-plus-confidence trust rule for the LLM — which needs no expert labels and leaves both models unchanged. A learned router is a natural extension (Section 9).

**Calibration.** Guo et al. [@guo2017calibration] showed that modern deep networks are often over-confident and that *temperature scaling*, a single scalar fitted on held-out data, is a simple and effective fix; calibration error is usually measured with the binned expected calibration error (ECE) [@naeini2015obtaining]. For pre-trained Transformers fine-tuned on text classification, Desai and Durrett [@desai2020calibration] found that models are relatively well calibrated in-domain and that temperature scaling further reduces in-domain calibration error. Calibration matters for a cascade because the escalation threshold is only interpretable — and only stable across retraining rounds — if the confidence it thresholds means the same thing each time.

**Model cascades and LLM routing.** Cascades that run cheap models first and expensive ones only when needed are an old idea in machine learning, from boosted detector cascades in vision [@viola2001rapid] to cascades of NLP models of increasing size that exit early when confident [@varshney2022model]. With LLM APIs the cost gap between models became large enough to make routing an economic question. FrugalGPT [@chen2023frugalgpt] queries a sequence of LLMs of increasing price and uses a learned scorer to decide whether to accept an answer or move to the next model; RouteLLM [@ong2024routellm] trains a router on human preference data to choose between a strong and a weak LLM per query. Our setting differs in two ways: the first stage is not an LLM but a small fine-tuned classifier, which is far cheaper and, on in-domain data, often more accurate than an LLM; and the last stage is a human queue, so the system can refuse to answer automatically.

**Intent detection on BANKING77.** BANKING77 was introduced by Casanueva et al. [@casanueva2020efficient] as a single-domain, fine-grained intent detection benchmark with many semantically close intents, together with efficient dual-sentence-encoder classifiers evaluated in full-data and few-shot settings. It has since become a standard benchmark for intent classification. We do not aim to improve the state of the art on it; we use it because its mix of easy and confusable intents makes the cost–accuracy trade-off of a cascade visible.

**Active learning and LLMs as annotators.** Active learning reduces labelling cost by choosing which examples to label, classically by uncertainty sampling [@lewis1994sequential; @settles2009active]. Several studies have shown that LLMs can replace or supplement human annotators for text classification at much lower cost, while also producing some label noise [@wang2021want; @gilardi2023chatgpt]. Our learning loop combines the two ideas: the cascade's own uncertainty decides which messages reach the LLM, and the LLM's trusted answers on informative messages become new training labels. Unlike *knowledge distillation* [@hinton2015distilling], the small model is not trained to match the LLM's output distribution on a transfer set; it receives hard labels for a small, selected set of hard cases, which is why we call the loop *LLM-assisted active learning*. Experiment G (gold labels instead of LLM labels) isolates the effect of LLM label noise.

<!-- References checked on 21 Nov 2026 (titles, authors, venues, years); RouteLLM updated to its ICLR 2025 version. -->

# 3. Dataset

We use **BANKING77** [@casanueva2020efficient] (CC BY 4.0), loaded from the Hugging Face Hub (`PolyAI/banking77`). It contains 13,083 English customer-support messages from the banking domain, each labelled with exactly one of 77 intents such as `card_arrival`, `exchange_rate`, `lost_or_stolen_card` or `transfer_fee_charged`. The official split has 10,003 training and 3,080 test messages.

**Class balance.** The test set is perfectly balanced (40 messages per intent). The training set is moderately imbalanced: the rarest intent (`contactless_not_working`) has 35 messages and the most frequent (`card_payment_fee_charged`) 187, with a median of 127. Because all our splits are stratified by intent, every split preserves these proportions; the per-split counts are saved with the splits (`data/splits/*/class_distribution.csv`). The smallest Calibration class has 5 messages, which is enough to fit a single temperature parameter and a global threshold but would not support per-class thresholds.

**Message length.** Messages are short: 11.9 words on average in the training set (median 10, 95th percentile 29, maximum 79), and 11.0 words in the test set. With the DistilBERT tokenizer the 95th percentile is 37 tokens; only 0.3 % of training messages exceed the 64-token limit we use, and those are truncated.

**Why it suits a cascade.** Most messages state their intent plainly and are easy for a fine-tuned model, but many intents are close neighbours. Table 2 lists the intent pairs S1 confused most often on the **Calibration** split (Test is not inspected for such analyses); the confusions are between intents whose distinction depends on a detail — *whether* a card has arrived versus *when* it will, a card fee versus a transfer fee, a failed top-up versus a reversed one.

| Confused intent pair | Errors (Calibration, n = 1,500) |
|---|---|
| `card_arrival` ↔ `card_delivery_estimate` | 6 |
| `card_not_working` ↔ `declined_card_payment` | 4 |
| `compromised_card` ↔ `lost_or_stolen_card` | 4 |
| `card_payment_fee_charged` ↔ `transfer_fee_charged` | 4 |
| `top_up_failed` ↔ `top_up_reverted` | 4 |
| `card_payment_not_recognised` ↔ `direct_debit_payment_not_recognised` | 4 |

: Table 2 — Most frequent S1 confusions on the Calibration split (8-epoch DistilBERT, both directions counted).

Two training examples illustrate how thin the boundary can be. *"I am still waiting on my card?"* is labelled `card_arrival`, while *"I need to get my card quickly"* is labelled `card_delivery_estimate`; *"I can't figure out why a transfer is still pending?"* is `pending_transfer`, while *"I am worried that too much time has gone by for a transfer to be completed."* is `transfer_not_received_by_recipient`. Some messages could reasonably carry either label, so a share of the remaining errors reflects label ambiguity rather than model failure; we return to this in the threats to validity (Section 8).

**Splits.** We keep the official test set as Test and split the official training set into Train, Calibration and Stream (60 / 15 / 25 %, stratified, seed 42); Table 3 in Section 4.1 gives the sizes and the role of each split.

# 4. Method

Figure 1 summarises the system. A message first goes to the small model (System 1, S1). Its logits are temperature-scaled into calibrated probabilities; if the top probability reaches a threshold τ the S1 label is accepted. Otherwise the message is escalated to an LLM (System 2, S2), which must choose among S1's top-k labels or answer `none_of_these`. A valid, trusted LLM answer is accepted; anything else goes to a (simulated) human queue. Escalated messages are stored, and between rounds a selection of LLM-labelled hard cases is used to retrain S1, after which the temperature and τ are refitted.

```text
message → S1 (DistilBERT) → logits → temperature scaling (T)
        → calibrated max-prob ≥ τ ? ── yes → ACCEPT S1 label
                         └── no → S2: LLM over S1's top-5 (+ none_of_these), JSON schema
                                   → valid ∧ trusted ∧ ≠ none_of_these ? ── yes → ACCEPT LLM label
                                                                   └── no → HUMAN QUEUE
escalated messages → buffer → selection → retrain S1 on Train + selected → refit T, τ → next round
```

: Figure 1 — Cascade architecture (text version).

![Figure 1 — BankCascade: S1 decides when its calibrated confidence clears τ; otherwise the LLM chooses among S1's top-5 and a trust rule accepts its answer or sends the message to the human queue; between rounds, LLM-labelled hard cases retrain S1.](figures/cascade.svg)

All parameters below are the values in `config/default.yaml`; the code that implements each step is named in brackets so that the report can be checked against the implementation.

## 4.1 Data splits

The official BANKING77 test set (3,080 messages) is kept untouched as **Test** and used only for reporting. The official training set (10,003 messages) is split, stratified by intent with a fixed seed (42), into three disjoint parts (Table 3) [`data/splits.py`]:

| Split | Share of official train | Messages | Used for |
|---|---|---|---|
| Train | 60 % | 6,001 | Fitting S1 (a 10 % stratified slice, 601 messages, is held out as a *dev* set for early stopping) |
| Calibration | 15 % | 1,500 | Temperature, threshold τ, prompt development — never for training |
| Stream | 25 % | 2,502 | Simulated incoming traffic for the learning loop, shuffled and cut into 4 chunks of ≈ 625 |
| Test | official test | 3,080 | Final reporting only |

: Table 3 — Data splits.

Disjointness is enforced in code: every split carries stable item IDs, and an assertion checks that no ID appears in two splits before every training run and before every round of the learning loop (including that retraining data selected from Stream never overlaps Calibration or Test). For the low-resource variant, only a stratified 30 % of Train (1,800 messages) is kept; the remainder is discarded rather than moved to Stream, so Calibration, Stream and Test are identical across the two settings.

## 4.2 System 1: fine-tuned DistilBERT

S1 is `distilbert-base-uncased` [@sanh2019distilbert] with a 77-way linear classification head [`models/transformer.py`]. Messages are truncated/padded to 64 tokens (BANKING77 messages are short). We fine-tune with AdamW (learning rate 5·10⁻⁵, weight decay 0.01, batch size 32), a linear learning-rate schedule with 10 % warm-up, for at most 8 epochs. After every epoch the cross-entropy on the dev slice of Train is computed; training keeps the weights of the epoch with the lowest dev loss and stops after 2 epochs without improvement. The Calibration split is never used for early stopping. The same code runs on CUDA (with mixed precision), Apple MPS or CPU.

As a classical baseline we also train TF-IDF features (word uni- and bi-grams, sublinear term frequency, minimum document frequency 2) with multinomial logistic regression (C = 10) [`models/tfidf.py`].

## 4.3 Uncertainty features and calibration

Given S1's logits $z \in \mathbb{R}^{77}$ and a temperature $T > 0$, calibrated probabilities are $p = \mathrm{softmax}(z / T)$. From $p$ we compute [`uncertainty/features.py`]:

- the **confidence** $\max_j p_j$,
- the **margin** between the two largest probabilities, $p_{(1)} - p_{(2)}$,
- the **entropy** $-\sum_j p_j \log p_j$,
- the **top-k labels** (k = 5), which become the LLM's candidates.

**Temperature scaling** [@guo2017calibration] fits a single scalar $T$ by minimising the negative log-likelihood of $\mathrm{softmax}(z/T)$ on the Calibration split, using a bounded scalar search over $T \in [0.05, 10]$ [`uncertainty/calibration.py`]. Because dividing all logits by the same positive constant does not change their order, temperature scaling never changes S1's predicted label or its top-k candidates; it only changes how much the confidence can be trusted. We measure calibration with the **expected calibration error** (ECE) over 15 equal-width confidence bins, $\mathrm{ECE} = \sum_b \frac{n_b}{N}\,\lvert \mathrm{acc}_b - \mathrm{conf}_b \rvert$, and plot reliability diagrams before and after scaling.

## 4.4 Routing and threshold selection

A message is **accepted by S1** if its calibrated confidence is at least τ (an optional additional margin condition is implemented but disabled in all experiments); otherwise it is **escalated** [`routing/router.py`]. τ is chosen on the Calibration split only, in one of two modes [`routing/thresholds.py`]:

- *target escalation rate* (default): the smallest τ for which at most 25 % of Calibration messages fall below it, i.e. the 25th percentile of calibrated confidence;
- *target selective accuracy*: the smallest τ for which S1's accuracy on the accepted Calibration messages reaches a target (97 %). This mode is used to measure "coverage at fixed accuracy" in the learning loop (Section 4.7).

To report the full trade-off we also sweep τ over 101 values in [0, 1] and record coverage and selective accuracy at each, which gives the risk–coverage curve.

## 4.5 System 2: candidate-restricted, schema-constrained LLM

Escalated messages are classified by `qwen2.5:7b-instruct` [@qwen2024qwen25], an open-weight instruction-tuned model served locally with Ollama [`llm/client.py`]. The client is provider-agnostic; any OpenAI-compatible API can be substituted through the configuration.

**Prompt.** The system message instructs the model to act as a bank's intent classifier, to choose only among the listed intents or `none_of_these`, to pick the main request when a message mentions several things, and to use low confidence when two candidates fit almost equally well. The user message contains the customer text followed by the **five candidate intents from S1's top-5**, each with its label name, a readable description and two example messages drawn from Train, plus the `none_of_these` option (full prompt in Appendix A) [`llm/prompt.py`]. Restricting the choice to S1's top candidates turns a 77-way problem into a 6-way one, which we expect a 7B model to handle better (the feasibility probe in Section 6 tests this against the full-label variant); its cost is that the LLM cannot recover a message whose true intent is outside S1's top-5 — such messages should end in `none_of_these` and therefore with a human. To avoid position bias towards S1's ranking, the candidates are shuffled with a deterministic per-message seed. A *full-label* variant that lists all 77 intents (without examples, to keep the prompt short) is used as a baseline.

**Constrained output and validation.** The model must return JSON `{"label", "confidence", "rationale"}`. For every request we build a JSON schema whose `label` field is an enumeration of exactly that request's candidates plus `none_of_these`, and `confidence` is one of `high`, `medium`, `low`; Ollama uses this schema for constrained decoding, so the model can only emit an allowed label [`llm/schema.py`]. The answer is still parsed and validated in code. If it is invalid, the model is asked once more with a short reminder; if the second answer is also invalid, the message goes to the human queue [`llm/system2.py`]. Decoding is greedy (temperature 0) with a fixed seed and at most 150 output tokens.

**Trust rules and human deferral.** The pre-specified rule (*self-confidence*) accepts an LLM answer only if it is valid, is not `none_of_these`, and its self-reported confidence is not `low`. Every other escalated message — invalid output, `none_of_these`, or low confidence — is **deferred to a simulated human queue** (an SQLite table recording the reason) [`loop/buffer.py`]. Deferred messages receive no automatic label and are never counted as correct in our main metrics. Because the feasibility probe showed that the LLM almost always claims high confidence (Section 6.2), we also evaluate two alternatives, both fixed on Calibration [`routing/fusion.py`, `llm/system2.py`]:

- *Agreement*: the LLM's answer is accepted only if it equals S1's top-1 label; otherwise the message is deferred.
- *Fusion*: S1's top-1 label and the LLM's label compete. The score of S1's label is S1's calibrated probability of it; the score of the LLM's label is S1's calibrated probability *of that label* plus a bonus w; the higher score wins, and if the LLM gives no usable label the message keeps S1's label. The LLM therefore overrules S1 unless S1 is clearly more confident in its own answer than in the LLM's. Optionally, messages whose winning score falls below a threshold are deferred; the threshold is set on Calibration for a given human budget. We use w = 0.5, the best value of a small grid (0–1) on the Calibration probe.

**Model and prompt versions.** The prompt above is version v1. Version v2 replaces the automatic descriptions (label name with spaces) by a hand-written one-line description for every intent — stating, for confusable pairs, the deciding detail — and shows four Train examples per candidate instead of two. Both were developed and compared on Calibration only. The final System 2 is a **QLoRA [@dettmers2023qlora] fine-tuned Qwen2.5-7B-Instruct** (`bankcascade-qwen7b`): LoRA [@hu2022lora] rank 16 on all attention and MLP projections of the 4-bit base model, two epochs over 5,400 Train messages (the early-stopping slice held out), learning rate 2·10⁻⁴, trained with Unsloth on a free Kaggle T4 GPU and exported to GGUF `Q4_K_M` for Ollama [`notebooks/finetune_s2_kaggle_7b.ipynb`]. Each training example is exactly the System 2 prompt the model sees at inference (v2 descriptions, no examples, prompt version ft1) followed by the target JSON; the candidates are the gold intent plus the four intents S1 finds most similar, shuffled, and 10 % of examples leave the gold out with target `none_of_these` [`llm/finetune_data.py`]. No Calibration or Test message is used.

**Caching and cost.** Every LLM call goes through an on-disk cache keyed by a SHA-256 hash of the model name, messages, schema, decoding parameters and prompt version [`llm/cache.py`]. Re-running an experiment therefore costs nothing, and the cached entry keeps the originally measured latency so that latency figures remain honest. Token counts are taken from the server response; the cost of each call is estimated as if the same tokens were processed by a low-cost hosted model ($0.15 per million input tokens and $0.60 per million output tokens), so that the cascade's cost saving can be expressed in money even though our runs are local.

## 4.6 LLM-assisted active learning loop

The Stream split simulates traffic arriving in four chunks of about 625 messages [`loop/rounds.py`]. Round 0 is the static cascade described above. In each round r = 1…4:

1. **Process** chunk r with the current cascade (current S1, T and τ). Every escalated message is stored in a buffer with its S1 prediction and uncertainty features, the LLM's answer, validity and trust flags, and the route taken. The ground-truth label is stored as well, *for analysis only*.
2. **Select** informative LLM-labelled cases [`loop/selection.py`]. A message is eligible if it was decided by the LLM (valid and trusted answer). Among eligible messages we keep those that are *informative*: the LLM disagreed with S1, or S1's margin was below 0.2 (S1 was torn between two intents even if the LLM agreed with its top choice). At most 30 messages per intent are kept per round, preferring the ones with the lowest S1 confidence. The selection code reads only the LLM's label; it does not have access to the ground-truth column, which is enforced by a unit test. In Experiment G the same rule is applied with ground-truth labels instead, as an upper bound.
3. **Retrain** S1 from the pre-trained DistilBERT checkpoint on Train plus *all* cases selected so far (replay, never hard cases alone). Retraining from the checkpoint rather than continuing from the previous round's model avoids compounding drift between rounds.
4. **Recalibrate**: refit T and re-choose τ on the unchanged Calibration split.
5. **Evaluate** the new cascade on Test (reporting only; no decision in the loop uses Test results).

We also record the **LLM label noise** of the selected training cases — the share whose LLM label differs from the ground truth — which quantifies how much incorrect supervision the loop injects.

## 4.7 What we measure

The main accuracy metric of a cascade is its **accuracy on automatically decided messages**, always reported together with the share of messages it decided (automated coverage). We also report a strict variant in which deferred messages count as errors, and — clearly labelled — an "oracle human" variant in which they count as correct. Further metrics are S1 coverage, escalation and deferral rates, S1 accuracy on accepted and on escalated messages, LLM accuracy on escalated messages, macro-F1, ECE, mean and 95th-percentile latency per message, and estimated cost per 1,000 messages. In the learning loop the key quantity is **S1 coverage at fixed target accuracy**: the share of Test messages S1 accepts when τ is set (on Calibration) so that S1's selective accuracy reaches 97 %. Definitions follow `docs/EXPERIMENTS.md` §4 and are implemented and unit-tested in `eval/metrics.py`.

# 5. Experimental setup

## 5.1 Systems compared

All systems are evaluated on the same Test set (3,080 messages) and every threshold, temperature and prompt is fixed beforehand on Calibration. Table 4 lists them; the code is in `eval/baselines.py` (static systems) and `loop/rounds.py` (adaptive systems), and each group is produced by one command (`run-static`, `run-rounds`).

| ID | System | Description |
|---|---|---|
| A | TF-IDF only | Logistic regression on TF-IDF features (Section 4.2) decides every message. |
| A′ | DistilBERT only | S1 decides every message; no escalation. |
| B | LLM only, full labels | Every message goes to the LLM with all 77 intents listed (no S1 involved). |
| B′ | LLM only, S1 top-5 | Every message goes to the LLM with S1's top-5 candidates — isolates the value of the LLM from the value of *routing*. |
| C | Random escalation | The same number of messages as E is escalated, but chosen uniformly at random (fixed seed); same LLM and trust rule. |
| D | Raw-confidence cascade | Cascade on the uncalibrated softmax (T = 1); its threshold τ_raw is chosen on Calibration for the same 25 % escalation target. |
| E | Calibrated cascade | The full static system of Section 4: temperature scaling, τ for 25 % escalation, LLM, self-confidence trust rule, human queue. |
| E′ | E, agreement rule | Same LLM answers; accepted only when the LLM confirms S1's top-1, otherwise deferred. |
| E″ | E, fusion rule | Same LLM answers; S1's calibrated probabilities arbitrate between S1's and the LLM's label (w = 0.5); nothing deferred except by rule. |
| E‴ | E″ + 5 % budget | Fusion with deferral below a score threshold fixed on Calibration for a 5 % human budget. |
| F | Adaptive cascade | E after each of the 4 rounds of the learning loop (Section 4.6), with LLM labels. |
| G | Adaptive cascade, gold labels | Same as F, but selected messages are labelled with their ground truth — an upper bound on what the loop could gain without LLM label noise. _(Stretch goal.)_ |

: Table 4 — Systems compared.

Comparing A′ with E tests whether escalation pays off (H1); C and D against E test whether *which* messages are escalated matters, and whether calibration matters for choosing them (H2, H3); B and B′ show what the LLM achieves alone and how much of its strength comes from the candidate restriction; F across rounds tests H4, and F against G tests H5.

To keep cost bounded, B′ is run first: its prompts are a superset of those of C, D and E (they use the same S1 candidates and per-message shuffling), so the cascades are then answered from the cache; E′, E″ and E‴ reuse exactly the same answers. **B and B′ are run on a fixed stratified Test subsample of 770 messages** (10 per intent, seed 42) instead of all 3,080, because on our hardware the LLM-only baselines alone would take more than ten hours; A′, E, E′ and E″ are also reported on that subsample for a like-for-like comparison. B is reported from the run with the zero-shot Qwen2.5-7B (prompt v2): the fine-tuned System 2 was never trained on the 77-label prompt, and B's role — showing what an LLM achieves on its own — is served by the zero-shot model.

## 5.2 Evaluation protocol

The protocol follows four rules, enforced in code where possible.

1. **Test is for reporting only.** No hyperparameter, threshold, temperature, prompt or selection rule is chosen by looking at Test. The prompt (version v1, Appendix A) was written from the specification before any evaluation; any later revision is developed on Calibration messages only — the feasibility probe uses the 200 Calibration messages on which S1 is least confident, and the System 2 comparison the 375 that the cascade escalates (Section 6.2) — and bumps the prompt version. The rule for adopting a new System 2 (≥ 3 points over the frozen one on those 375 messages) was written down before the candidates were run.
2. **No leakage between splits.** Item-ID disjointness of Train, its dev slice, Calibration, Stream and Test — and of the cases selected from Stream for retraining — is asserted before every training run.
3. **Deferred is not correct.** Messages deferred to the human queue are never counted as correct in the main metric; the "oracle human" variant is reported separately and labelled as such.
4. **Selection never sees gold labels** in the LLM-label setting; a unit test makes the selection fail if it accesses the ground-truth column.

Metrics are those defined in Section 4.7. Every experiment writes a results folder containing the fully resolved configuration, the git commit hash, all scalar metrics (`metrics.json`), per-message predictions, the threshold sweep and reliability tables, and the charts, so that every number in this report can be traced to a run.

**Seeds.** All randomness (splits, S1 initialisation and data order, candidate shuffling, LLM sampling seed, random escalation) is derived from a single seed (42). Because of the one-week schedule each system is trained once; we therefore do not report variance across seeds, and differences of a fraction of a percentage point should not be over-interpreted (Section 8).

## 5.3 Hardware, software and models

Development started on an Apple M1 laptop (16 GB, macOS 27), where DistilBERT was first fine-tuned through PyTorch's MPS backend (≈ 13 minutes per 8-epoch run). The reported experiments ran on a Windows 10 desktop with an NVIDIA GTX 1660 Super (6 GB): S1 training and inference on the GPU with mixed precision, the LLM served by Ollama 0.40.16 with flash attention, an 8-bit KV cache, one request at a time and a 2,048-token context (the longest prompt, the 77-label variant with v2 descriptions, is ≈ 1,700 tokens). A 7B model at 4-bit `Q4_K_M` quantisation does not fit entirely in 6 GB: about 16 % of it runs on the CPU, which explains a per-call latency of 3–5 s. S1 latency is measured on the CPU at batch size 1, the relevant setting for answering one incoming message. The QLoRA fine-tuning of System 2 ran on a free Kaggle NVIDIA T4 (16 GB). The splits, trained S1 and LLM cache were copied between machines so that both used identical data and answers.

Software (desktop): Python 3.12.10, PyTorch 2.11.0 (CUDA 12.8), Transformers 5.23.0, scikit-learn 1.9.1, NumPy 2.5.5, pandas 3.1.1. The dependency set is pinned by `requirements.txt` and the resolved configuration is saved with every run.

## 5.4 Latency and cost accounting

**Latency** is wall-clock time per message. A message accepted by S1 costs S1's measured mean CPU latency; an escalated message costs S1's latency plus the total time of its LLM call(s), including a retry if one was needed. Baseline B, which does not use S1, is charged the LLM time only. LLM calls are made one at a time, so the figures are per-request latencies without batching; a production deployment with batching or a GPU server would be faster, but the *ratio* between the paths is what matters for the comparison. Because responses are cached, re-running an experiment is instant, but the cache stores and reports the latency measured on the first call.

**Cost** is estimated from token counts returned by the server, priced as if served by a low-cost hosted model at $0.15 per million input tokens and $0.60 per million output tokens (configurable). Messages decided by S1 are counted as free, which ignores the (small) cost of hosting S1. We report cost per 1,000 messages and the saving of each system relative to the LLM-only baseline B. Absolute figures depend on the assumed prices; relative savings depend mainly on the escalation rate and on prompt length.

# 6. Results

## 6.1 System 1 and calibration

Fine-tuned for 8 epochs on 5,400 messages, DistilBERT reaches **89.4 %** accuracy on Calibration (macro-F1 0.891, top-5 accuracy 0.982) and **91.3 %** on Test (macro-F1 0.913, top-5 0.985), with a mean CPU latency of 75 ms per message (p95 80 ms) on the desktop. TF-IDF with logistic regression reaches 86.4 % on Test. The gap to published BANKING77 results (≈ 93 %) is expected: by design S1 sees only 54 % of the official training messages, the rest being reserved for Calibration and the Stream.

**Calibration barely changes this model.** The fitted temperature is T = 0.99: the 8-epoch model is already close to calibrated (ECE on Calibration 0.025 → 0.023; on Test 0.020 → 0.022). The calibrated and raw thresholds for 25 % escalation are almost identical (τ = 0.936, τ_raw = 0.933), and systems D and E route nearly the same messages (Section 6.3). The effect depends on the model and its training length: the same DistilBERT trained for 5 epochs was clearly under-confident (T = 0.78, ECE 0.068 → 0.017), and so was RoBERTa-base trained for 8 epochs at a lower learning rate (T = 0.81, ECE 0.063 → 0.024).

**Encoder choice.** RoBERTa-base, trained with the same protocol, reached 89.7 % on Calibration (+0.3 points), within the noise of a 1,500-message split and below the 1-point gain we required before adopting a 3.5× slower model whose training is repeated in every round of the loop; DeBERTa-v3-base diverged during training. DistilBERT was kept (decision log D-015).

At τ = 0.936, S1 keeps 75 % of Calibration messages with 98.0 % accuracy; the remaining 25 % are genuinely hard — S1 is right on only 63.7 % of them, and the true intent is among its top-5 candidates for 93.6 %.

## 6.2 System 2 and trust rules (Calibration)

All System 2 and trust-rule choices were made on the 375 Calibration messages that the cascade escalates at τ (the 25 % least confident), with a cascade-level estimate in which the other 1,125 messages keep S1's label (Table 5).

| System 2 (candidates mode) | LLM acc. on escalated | Self-confidence: acc. / coverage | Agreement: acc. / coverage | Fusion: acc. (coverage 100 %) | Latency |
|---|---|---|---|---|---|
| Qwen2.5-7B zero-shot, prompt v1 | 0.549 | 0.878 / 99.3 % | 0.954 / 87.6 % | — | 5.1 s |
| Qwen2.5-7B zero-shot, prompt v2 | 0.584 | 0.892 / 98.7 % | 0.955 / 88.3 % | 0.904 | 5.4 s |
| Qwen2.5-3B zero-shot, v2 | 0.464 | 0.873 / 97.4 % | 0.952 / 86.1 % | — | 2.1 s |
| Qwen2.5-3B fine-tuned (1 epoch) | 0.475 | 0.890 / 95.9 % | 0.951 / 87.0 % | — | 1.0 s |
| Gemma 4 E4B zero-shot, v2 | 0.589 | 0.902 / 97.8 % | 0.956 / 87.9 % | 0.907 | 2.6 s |
| Llama 3.1 8B zero-shot, v2 | 0.555 | 0.875 / 99.8 % | 0.951 / 88.1 % | — | 6.3 s |
| **Qwen2.5-7B fine-tuned (2 epochs)** | **0.621** | 0.911 / 97.7 % | 0.948 / 90.3 % | **0.905** | 2.9 s |

: Table 5 — System 2 candidates on the 375 escalated Calibration messages. S1 alone: 0.637 on these messages, 0.894 on all of Calibration. Accuracy columns are on automatically decided Calibration messages.

Three findings drove the final design. First, **the zero-shot LLM is weaker than S1 on exactly the messages it receives** (0.549–0.589 vs 0.637), although it is right on a different subset: in the first probe each model alone was right on 45 of 200 messages, and when they agreed they were right 64.5 % of the time. With the self-confidence rule, which trusts the LLM 95–97 % of the time, the cascade therefore does not beat S1 alone. Second, better instructions help modestly (prompt v2: +3.5 points), fine-tuning on Train helps at 7B (+3.7 points over zero-shot, and half the latency) but not at 3B (+1.1), and model size matters most (3B → 7B zero-shot: +12 points). Third, **the trust rule matters more than the model**: the agreement rule raises accuracy on decided messages to ≈ 0.95 but defers ≈ 12 % of all messages, while the fusion rule turns the complementarity into accuracy without deferring anything — 0.904–0.907 versus 0.894 for S1 alone, almost independently of which LLM is used. With a 5 % human budget, fusion reaches 0.929 on decided messages (score threshold 0.743).

Following the rule fixed before these probes (adopt a new System 2 only if it beats 0.584 by at least 3 points), the fine-tuned Qwen2.5-7B became System 2; E″ and E‴ were added to the Test evaluation as the improvement found on Calibration, while E keeps the pre-specified rule (D-018).

## 6.3 Static cascade vs baselines (Test)

Table 6 reports every system on the official Test set (run `20261121-052323_final_run-static`; B from run `20261120-193220`, zero-shot Qwen2.5-7B). The strict column counts a message sent to a human as an error; p-values are exact McNemar tests against A′ on the same 3,080 messages (strict correctness).

| System | Acc. on decided | Acc., deferred = wrong | S1 decides | To human | Cost / 1,000 msgs | Mean latency | vs A′ (fixed / broken, p) |
|---|---|---|---|---|---|---|---|
| A — TF-IDF | 0.864 | 0.864 | 100 % | 0 % | $0 | 1 ms | |
| A′ — DistilBERT alone | 0.913 | 0.913 | 100 % | 0 % | $0 | 70 ms | |
| B′ — LLM alone, top-5 † | 0.923 | 0.901 | 0 % | 2.3 % | $0.063 | 2.9 s | |
| B — LLM alone, 77 labels † ‡ | 0.670 | 0.669 | 0 % | 0.1 % | $0.276 | 12.8 s | |
| C — random escalation | 0.911 | 0.908 | 74 % | 0.3 % | $0.016 | 0.80 s | 18 / 34, p = 0.04 |
| D — raw-confidence cascade | 0.928 | 0.914 | 74 % | 1.5 % | $0.016 | 0.79 s | |
| E — calibrated cascade, self-confidence | **0.928** | 0.914 | 74 % | 1.5 % | $0.016 | 0.79 s | 89 / 87, p = 0.94 |
| E′ — agreement rule | **0.958** | 0.885 | 74 % | 7.7 % | $0.016 | 0.79 s | 0 / 87 |
| **E″ — fusion rule** | 0.922 | **0.922** | 74 % | **0 %** | $0.016 | 0.79 s | **51 / 23, p = 0.0015** |
| E‴ — fusion + 5 % budget | 0.944 | 0.906 | 74 % | 4.1 % | $0.016 | 0.79 s | 25 / 47, p = 0.013 |

: Table 6 — Static systems on Test. † on the stratified 770-message subsample (A′ there: 0.904; E″: 0.922; E: 0.916 strict). ‡ zero-shot model, earlier run.

**H1 — partly.** The pre-specified cascade E is more accurate than S1 alone on the messages it decides (0.928 vs 0.913 at 98.5 % coverage), but once its 1.5 % deferrals count as errors the difference vanishes (0.914 vs 0.913; the LLM fixes 89 of S1's errors and breaks 87 messages, deferrals included). On the 792 escalated messages S1 and the fine-tuned LLM are equally accurate (70.3 % vs 70.6 %) but right on different messages (each alone on 87–89), the same complementarity seen on Calibration. The **fusion rule** turns it into a real gain: E″ reaches **0.922 without deferring any message**, +0.9 points over S1 alone, significant (51 vs 23 discordant messages, p = 0.0015). This rule was chosen on Calibration (Section 6.2) and transferred to Test unchanged.

**H2 — yes.** Escalating the same number of randomly chosen messages (C) is *worse* than not escalating at all (0.908, p = 0.04): random messages are mostly easy ones that S1 already gets right, and the LLM is slightly less accurate than S1 on them. Confidence-based routing is what makes the LLM useful.

**H3 — no effect here.** With T = 0.99, the raw-confidence cascade D and the calibrated cascade E route almost the same messages and obtain identical accuracy; ECE on Test moves from 0.020 to 0.022 (Section 6.1).

**Accuracy versus human work.** Deferral buys accuracy on what remains automated: the agreement rule E′ is right on 95.8 % of the messages it decides and fusion with a 5 % budget (E‴) on 94.4 %, at the price of 7.7 % and 4.1 % of messages for human review. Whether that is worth it is a business decision, and the threshold that sets the budget was fixed on Calibration (5 % there, 4.1 % on Test).

**Cost and latency.** The fine-tuned LLM used alone with S1's candidates (B′) is slightly more accurate than S1 on the messages it decides (0.923 vs 0.904 on the same subsample; 0.901 vs 0.904 once its 2.3 % deferrals count as errors), but it costs about four times as much as the cascade and is about 40 times slower than S1. Every cascade sends a quarter of the traffic to the LLM and costs ≈ $0.016 per 1,000 messages — 74 % less than B′ and 94 % less than the 77-label LLM — with a mean latency of 0.8 s instead of 2.9 s (B′) or 12.8 s (B).

## 6.4 Learning loop
Table 7 follows the adaptive cascade F over four rounds (run `20261121-065047_final_run-rounds-llm`; same frozen setup as E, self-confidence rule). Each round processed one Stream chunk of ≈ 625 messages, selected LLM-labelled hard cases, retrained S1 from the pre-trained checkpoint on Train plus all selected cases (≈ 24 minutes per retraining on the desktop GPU), recalibrated T and τ on Calibration, and evaluated on Test.

| Round | Cases added (cum.) | LLM label noise | T | τ | S1 accuracy | S1 coverage at 97 % target | Escalated | To human | Cascade acc. on decided | Cascade acc., deferred = wrong |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 | — | 0.99 | 0.936 | 91.33 % | 83.8 % | 25.7 % | 1.5 % | 92.8 % | 91.40 % |
| 1 | 52 | 52 % | 0.91 | 0.921 | 91.07 % | 80.6 % | 25.2 % | 2.0 % | 93.2 % | 91.40 % |
| 2 | 96 | 57 % | 0.98 | 0.936 | 91.53 % | 83.0 % | 25.4 % | 1.9 % | 92.6 % | 90.84 % |
| 3 | 141 | 57 % | 0.97 | 0.933 | 91.27 % | 82.8 % | 25.8 % | 2.0 % | 92.5 % | 90.62 % |
| 4 | 192 | 57 % | 0.97 | 0.935 | 91.33 % | 83.6 % | 26.1 % | 1.9 % | 92.3 % | 90.49 % |

: Table 7 — Learning loop (F) on Test, per round. "Coverage at 97 % target" is the share of Test messages S1 accepts when τ is set on Calibration for 97 % selective accuracy.

**H4 is not supported.** After four rounds S1's accuracy (91.33 %) and its coverage at fixed accuracy (83.6 % vs 83.8 %) are back where they started, after fluctuations of a few tenths of a point, and the cascade's strict accuracy drifts down by 0.9 points. Temperature scaling did its job — T and τ stay within a narrow band as S1 is retrained, so the escalation rate stays near 25 % (H3's second clause) — but the loop does not teach S1 anything useful.

**Why: informative cases are exactly the ones the LLM cannot label.** The selection rule keeps escalated messages that the LLM answered with trust *and* that are informative — the LLM disagreed with S1, or S1's margin was small. In round 1, 46 of the 52 selected messages were disagreements, and on disagreements the LLM is right only 48 % of the time (S1: 28 %); where the two agree, the label is right 81 % of the time but such cases are excluded as uninformative. More than half of the labels added to S1's training data are therefore wrong (52–57 % in every round), and 192 noisy examples — 3.4 % more data — cannot improve a model trained on 5,400 clean ones. The ground truth used for this diagnosis was read only after the fact, from the buffer; it played no role in selection.

This is the trade-off at the heart of LLM-assisted active learning made concrete: the cases worth learning from are those on which the annotator is least reliable. Two consequences follow for the design. The disagreements should be routed to *humans*, whose labels can then be learned from (the human queue becomes the loop's labelling source); and an LLM label should only be trusted for training when an independent signal supports it — the fusion score of Section 4.5, self-consistency, or agreement with a second model. Experiment G (gold labels on the same selection) would bound what the loop could gain without label noise; it was not run within the time budget.

# 7. Error analysis

All examples are Test messages from the final run, analysed after the fact; nothing here fed back into the system.

**Where the errors are.** S1 alone makes 268 errors on Test; the fusion cascade E″ makes 240. In both, errors concentrate on the same near-synonymous pairs: `verify_my_identity` ↔ `why_verify_identity` (10 S1 errors → 8 with fusion), `card_arrival` ↔ `card_delivery_estimate` (7 → 8), `balance_not_updated_after_bank_transfer` ↔ `transfer_not_received_by_recipient` and ↔ `transfer_timing` (7 each, unchanged), `exchange_via_app` ↔ `fiat_currency_support` (5 → 8). The cascade reduces the total, but it does not remove the hardest confusions: these pairs differ by a detail that the message often does not state.

**An LLM rescue.** *"Do these virtual cards have any caps on using them?"* — S1 hesitates (calibrated confidence 0.57) and prefers `getting_virtual_card`; the LLM chooses `disposable_card_limits`, which is correct, and fusion accepts it because S1 also gave that intent a reasonable probability. Similarly *"Ordered awhile back, what is the ETA in the US?"* is sent by S1 to `country_support` (0.45, misled by "US") and rescued as `card_delivery_estimate`. Fusion produced 51 such rescues.

**An LLM mistake.** *"I want to make a currency exchange to EU."* — S1 is right (`fiat_currency_support`, 0.55) but the LLM picks `exchange_via_app` and fusion follows it. *"The account transfer I was trying to do failed."* is labelled `beneficiary_not_allowed` in the dataset; S1 got it, the LLM answered `failed_transfer` — arguably the more natural reading. Several of the 23 messages that fusion breaks are of this kind, where the gold label itself is debatable, a known property of BANKING77.

**A deferral.** With the pre-specified rule, all 46 deferrals of E come from `none_of_these`. For *"I think my identity has been stolen, can you check on unauthorized charges?"* (gold `compromised_card`), S1's candidates were led by `unable_to_verify_identity`; the LLM rejected all five — a sensible refusal that sends the message to a human. Under the agreement rule, the 236 deferred messages are an even mix: S1 was right on 87 of them and the LLM on 89, so deferral mostly removes genuinely contested cases rather than one model's mistakes.

**What the explanation is worth.** The fine-tuned LLM's one-sentence rationale is, in practice, the hand-written description of the intent it chose (for example *"The customer asks HOW LONG card delivery takes…"*), because the training targets were built from those descriptions. Fine-tuning therefore improved accuracy and halved latency but turned the zero-shot model's free-text justifications into templates; the decision trace (route, S1 confidence, candidates, chosen label, trust rule) remains, but the rationale itself no longer adds information.

# 8. Discussion and limitations

<!-- Structure: 8.1–8.2 are written against the results and must be revised once Section 6 is
filled; 8.3–8.5 hold regardless of the outcome. Do not state any result here that is not in
Section 6. -->

## 8.1 When does the cascade help?

**Only when the second stage brings information the first lacks — and the trust rule uses it.** Escalation can only raise accuracy if, on the escalated messages, the LLM is right where S1 is wrong more often than the reverse. On Test the fine-tuned LLM and S1 are equally accurate on those messages (70.6 % vs 70.3 %) but right on different ones. A rule that simply believes the LLM (E) therefore trades 89 fixes for 87 breaks: no gain. The fusion rule keeps S1's answer when S1 is clearly more confident and otherwise lets the LLM's choice win; it fixes 51 messages and breaks 23, a significant +0.9 points with no deferral. The lesson generalises: in a cascade, *how* the second stage's answer is combined with the first stage's evidence matters as much as how good the second stage is — on Calibration, fusion gave almost the same accuracy with three different LLMs (0.904–0.907).

**Which messages are escalated matters (H2).** Random escalation of the same 26 % of traffic lowers accuracy below S1 alone (0.908): those messages are mostly easy, S1 already gets them right, and the LLM can only break them. Confidence-based routing concentrates the LLM on the messages S1 is likely to get wrong.

**The LLM's strength comes largely from the candidate restriction.** The same zero-shot 7B model is right on 67.0 % of Test messages when it must choose among all 77 intents (B) but on 83.4 % when choosing among S1's five candidates (B′ in the zero-shot run of 20 Nov); fine-tuning then raises B′ to 92.3 %. S1 narrows the space; the LLM discriminates within it. The price is that a message whose intent is not in S1's top-5 can at best be refused (`none_of_these`), which is what all 46 deferrals of E are.

**Deferral buys accuracy on what is automated, not overall accuracy.** Sending contested messages to humans raises accuracy on decided messages from 92.2 % (fusion) to 94.4 % (fusion, 4.1 % deferred) or 95.8 % (agreement, 7.7 % deferred), but each deferred message is one more for a human; under the strict metric deferral always costs. The deferred messages are genuinely contested — under the agreement rule S1 was right on 87 of them and the LLM on 89.

**Cost and speed are where the cascade wins without ambiguity.** Three quarters of the traffic never reaches the LLM; the cascade costs ≈ $0.016 per 1,000 messages and answers in 0.8 s on average, against 2.9 s for the fine-tuned LLM alone and 12.8 s for the 77-label LLM.

## 8.2 The role of calibration

Calibration turned out to matter less than we expected. Our hypothesis H3 followed the common finding that modern networks are over-confident [@guo2017calibration]. With 5 training epochs our DistilBERT was in fact *under*-confident (fitted temperature T = 0.78), and temperature scaling reduced its calibration error on the Calibration split from 0.068 to 0.017. After training for 8 epochs — chosen because the dev loss was still falling, not for calibration — the model was already close to calibrated (T = 0.99; ECE 0.025 before and 0.023 after scaling), and the calibrated and raw thresholds for a 25 % escalation rate were almost identical (0.936 vs 0.933). This agrees with the observation that fine-tuned pre-trained Transformers tend to be reasonably well calibrated in-domain [@desai2020calibration].

Two consequences follow. First, systems D and E route nearly the same messages, so their comparison says little about the value of calibration *for this model*; the 5- versus 8-epoch contrast is more informative. Second, temperature scaling still earns its place in the design as a safeguard: it costs one scalar fitted on held-out data, it never changes predictions, and in the learning loop — where S1 is retrained on different data every round — it is what keeps the meaning of τ stable (the per-round temperatures and thresholds are reported in Section 6.4). On Test, ECE is 0.020 before and 0.022 after scaling: no improvement for this model.

## 8.3 Threats to validity

**One dataset, one language, clean text.** BANKING77 is English, single-domain and made of short, well-formed messages. Real support traffic contains typos, several requests in one message, other languages and code-switching. The relative behaviour of S1 and the LLM may differ there; in particular, the LLM's robustness to unusual phrasing is under-exercised.

**Noisy reference labels.** We score both S1 and the LLM against BANKING77's labels, which are themselves imperfect: several intent pairs overlap (Section 3), and some messages could reasonably carry either label. An LLM answer counted as "wrong" may be a defensible reading, and the measured LLM label noise in the learning loop is an upper bound on real noise. A manual review of a sample of disagreements would quantify this; we did not have time to do it systematically. (Section 7 gives examples where the LLM's answer is arguably more natural than the gold label.)

**Simulated human reviewer.** Deferred messages are assumed to be resolved by a human, but no human was involved: we neither model human error nor the cost and delay of review. This is why our main metric never counts deferred messages as correct, and why the "oracle human" accuracy is labelled as such — it is the best case, not an estimate.

**No real distribution shift.** The Stream split is drawn from the same distribution as Train, so the learning loop is tested on more of the same kind of data rather than on new products, new phrasing or seasonal changes. Any gain the loop shows is a gain from *additional, well-chosen labels*, not from adaptation to drift; and the loop's behaviour under drift — where the trust rule and threshold matter most — remains untested.

**Selection of the threshold and of the target rate.** τ is chosen on Calibration for a 25 % escalation target, a value fixed in advance rather than optimised. A different target moves every cascade along its accuracy–cost curve; the risk–coverage curve and the τ sweep (Section 6.2) show the whole trade-off so that the reader is not bound to our operating point.

**One seed, one run per system.** Each system was trained once (seed 42). Fine-tuning variance on BANKING77 can plausibly shift accuracy by a few tenths of a percentage point between seeds, which is the same order as some of the differences we report. Differences of that size should be read as "no clear difference" rather than as rankings.

**Hardware-dependent latency and estimated cost.** Latencies were measured on one laptop with a 4-bit 7B model served one request at a time; a GPU server, batching or a hosted API would change absolute numbers by an order of magnitude. Costs are estimates from token counts and assumed prices. The comparisons that are robust to these assumptions are *ratios* — the share of messages that reach the LLM, and the cost of a cascade relative to sending everything to the LLM.

**The LLM is one model with one prompt.** Results are for Qwen2.5-7B-Instruct with prompt v1 and greedy decoding. A larger or newer model, a different prompt, or self-consistency voting could change the LLM's accuracy on escalated messages, which is the single quantity that most determines whether escalation pays off.

## 8.4 Ethical considerations

The system is a research prototype and must not make real banking decisions without human oversight. Three design choices reflect this: the cascade can decline to answer (the human queue), deferred messages are never counted as successes, and the LLM is evaluated as a fallible component rather than an oracle — Section 7 shows messages it got wrong. Intent routing errors in a real bank are not symmetric: misrouting a report of a stolen card or of an unauthorised payment is far more harmful than misrouting a question about exchange rates. A deployment would need intent-specific thresholds or rules that always send safety-critical intents (such as `compromised_card`, `lost_or_stolen_card`, `card_payment_not_recognised`) to a human or to a fast-track queue, which our single global threshold does not provide.

On data and privacy: BANKING77 is public and contains no personal information. Running the LLM locally, as we did, keeps messages on the machine; sending real customer messages to a hosted LLM API would raise data-protection questions (consent, data residency, retention) that a deployment would have to resolve before any of our cost estimates become relevant.

## 8.5 Practical lessons

- **Measure the LLM where it will be used.** What decides whether the cascade helps is the LLM's accuracy on the messages S1 is unsure about, not its accuracy overall. A small probe on low-confidence Calibration messages, run before the full experiments, measures exactly this at a fraction of the cost. Ours showed, before any Test run, that the zero-shot LLM was no more accurate than S1 on the messages it would receive (0.470 vs 0.470 on 200 messages), which redirected the work towards the trust rule and a fine-tuned System 2.
- **Constrain the LLM's output.** A per-request JSON schema whose label field can only take the allowed values removes most invalid answers by construction; validation and one retry handle the rest. In all our runs the share of invalid LLM answers was 0 %.
- **Cache everything.** At several seconds per call on a laptop, the experiments in this report would be impractical to repeat without a response cache; with it, re-running any experiment is free and the reported latencies stay those of the first call.
- **Budget for LLM time.** On our hardware the LLM, not model training, was the bottleneck of the project's schedule.

# 9. Conclusion and future work

<!-- Only the bracketed sentences depend on results. Keep the answer to the research question
to what Section 6 supports, including a "no" if that is what the numbers say. -->

## 9.1 Conclusion

We built and evaluated a calibrated System 1 / System 2 cascade for classifying banking customer messages into 77 intents. A fine-tuned DistilBERT answers when its temperature-scaled confidence clears a threshold chosen on held-out data; otherwise an open-weight 7B LLM — fine-tuned with QLoRA on the training messages — chooses among DistilBERT's five most likely intents through a schema-constrained JSON answer; a trust rule decides whether that answer is accepted or the message goes to a human queue. Between rounds, escalated messages that the LLM labelled confidently and that DistilBERT found hard are added to its training data, and the model is retrained and recalibrated.

Our research question asked whether such a cascade can match the accuracy of the best single system while sending only a small share of messages to the LLM, and whether selective LLM-assisted retraining reduces LLM usage over time.

- Escalating the 26 % least-confident messages pays off only with the right trust rule: believing the LLM (E) gives 92.8 % accuracy on decided messages but no gain once its 1.5 % deferrals count as errors (91.4 % vs 91.3 % for DistilBERT alone), whereas the **fusion rule**, chosen on Calibration, reaches **92.2 % with no deferral** (+0.9 points, p = 0.0015), at 94 % lower cost than the LLM alone. Random escalation is worse than none (90.8 %). (H1 partly, H2)
- On the messages it receives, the LLM is no more accurate than DistilBERT (70.6 % vs 70.3 % on Test) but right on different ones — the complementarity the fusion rule exploits. Restricting it to DistilBERT's five candidates is what makes it competitive (83 % vs 67 % with all 77 intents for the same zero-shot model; 92 % after fine-tuning), and fine-tuning helped at 7B (+3.7 points on Calibration) but not at 3B.
- Selective LLM-assisted retraining did **not** reduce LLM usage: over four rounds S1's coverage at fixed accuracy stayed at 83.6–83.8 % and the escalation rate near 25 %, because 52–57 % of the selected LLM labels were wrong — the informative cases are precisely those the LLM labels unreliably. (H4 not supported; H5 not tested)
- Calibration mattered less than expected: the 8-epoch DistilBERT was already close to calibrated (fitted temperature 0.99), while the 5-epoch model was under-confident and benefited clearly from temperature scaling. We keep temperature scaling as a cheap safeguard whose main value is keeping the escalation threshold meaningful as the model is retrained. (H3)

Beyond the numbers, the project shows that the parts of a cascade that are easy to overlook — validating the LLM's output, letting the system refuse to answer, never counting refusals as successes, and keeping every threshold and prompt decision away from the test set — are what make its results trustworthy.

## 9.2 Future work

Several extensions were planned but descoped to fit a one-week schedule, and others follow from our limitations (Section 8.3).

- **Self-consistency.** Querying the LLM three times with sampling and trusting only a majority answer [@wang2023selfconsistency] would give a better trust signal than the model's self-reported confidence, at three times the LLM cost for escalated messages. It is implemented (`llm.n_samples: 3`) but was not evaluated.
- **A learned router.** Instead of a single confidence threshold, a small classifier trained on Calibration could predict S1's errors from several uncertainty features (confidence, margin, entropy, agreement between two S1 seeds), in the spirit of learning to defer [@mozannar2020consistent].
- **Intent-specific risk.** Safety-critical intents (a lost or stolen card, an unrecognised payment) deserve stricter thresholds or mandatory human review than routine ones; cost-sensitive routing would make the cascade's errors less harmful, not just less frequent.
- **Real distribution shift.** Evaluating the learning loop on traffic that changes over time — new products, new phrasings, a different bank — would test whether it adapts, which our same-distribution Stream cannot show.
- **A real human in the loop.** Replacing the simulated reviewer with annotators would measure review cost and human error, and would allow correcting the LLM's labels before they are used for retraining.
- **Multilingual and dialectal messages.** Customer messages in Tunisia can mix Tunisian Arabic (often written in Latin script), French and English. Extending the cascade to such data would require an intent-labelled corpus — existing Tunisian resources such as TSAC are labelled for sentiment, not intent — and would test whether the LLM's broader language coverage makes escalation more valuable than it is on clean English text.
- **Stronger or cheaper System 2.** We compared five LLMs of 3–9 B parameters on Calibration (Section 6.2); hosted APIs and larger models would show how far the accuracy–cost trade-off moves, and whether a stronger second stage changes the finding that the trust rule matters more than the model. Fine-tuning targets should also keep a free-text rationale, so that explanations survive fine-tuning (Section 7).
- **Variance across seeds.** Repeating the main experiments with several training seeds would turn our point estimates into intervals and settle the smaller differences.

# References

<!-- Pandoc citations resolve against report/references.bib. -->

# Appendix A. System 2 prompt

The final System 2 prompt (version ft1) is the candidate-restricted prompt of `docs/LLM_PROMPT.md` with the v2 hand-written descriptions and no examples; the full-label variant lists all 77 intents in the same format. The JSON schema of each request restricts `label` to that request's five candidates plus `none_of_these` (Section 4.5). Below is a real exchange from the final Test run: S1 hesitated (top-1 `lost_or_stolen_card`, calibrated confidence 0.468 < τ = 0.936), the candidates are S1's top-5 in shuffled order, and the fine-tuned LLM chose the correct intent, which the fusion rule accepted.

```text
SYSTEM:
You are an intent classifier for a bank's customer-support system.
Your job is to choose the single intent that best matches the customer's message.
Rules:
- Choose ONLY from the candidate intents provided, or "none_of_these" if none fits.
- Read the whole message; customers may mention several things — pick the main request.
- Answer with JSON only, following the given schema. Keep the rationale to one sentence.
- Use "low" confidence if two candidates fit almost equally well.

USER:
Customer message:
"""Where will I find my card?"""

Candidate intents:
- card_linking: wants to link or reconnect a card to the app/account (e.g. a card they found again)
- getting_spare_card: wants an additional / spare / second card (e.g. for family)
- order_physical_card: wants to order a physical card
- card_arrival: ordered a card that HAS NOT ARRIVED yet / is late or missing; asks where it is
- lost_or_stolen_card: card was LOST or STOLEN (they no longer have it)
- none_of_these: none of the intents above matches the message.

Return JSON: {"label": ..., "confidence": "high|medium|low", "rationale": ...}

ASSISTANT:
{"label": "order_physical_card", "confidence": "high", "rationale": "The customer wants to order a physical card."}

```

