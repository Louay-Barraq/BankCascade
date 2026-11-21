"""Tiny local server for the web app (stdlib only — no new dependency).

Serves `app/web/` (and `design/` for the tokens) and one live endpoint:

    POST /api/classify  {"text": "...", "use_llm": true}

which returns the full trace of a message through the cascade: S1 top-5 with calibrated
probabilities, the router decision against τ, the LLM's (cached) answer among its shuffled
candidates, and the outcome under each trust rule (self-confidence, agreement, fusion).
Local use only (binds 127.0.0.1). No training or tuning happens here.
"""

from __future__ import annotations

import json
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from cascade.config import Config
from cascade.routing.fusion import fusion_decision
from cascade.utils import get_logger, sha256_text

log = get_logger(__name__)
ROOT = Path(__file__).resolve().parents[3]  # repo root
WEB_DIR = ROOT / "app" / "web"


class CascadeService:
    """Loads S1, calibration and System 2 once; classifies single messages with a full trace."""

    def __init__(self, cfg: Config) -> None:
        from cascade.llm.client import make_client
        from cascade.llm.system2 import System2
        from cascade.pipeline.calibrate import CalibrationResult
        from cascade.pipeline.context import get_label_info, get_s1, get_splits, s1_model_dir

        self.cfg = cfg
        splits = get_splits(cfg)
        self.labels = get_label_info(cfg, splits)
        self.s1 = get_s1(cfg)
        self.cal = CalibrationResult.load(s1_model_dir(cfg))
        self.s2 = System2(
            cfg.llm,
            make_client(cfg.llm),
            self.labels,
            Path(cfg.paths.artifacts_dir) / "llm_cache",
            cfg.seed,
        )
        self.lock = threading.Lock()

    def classify(self, text: str, use_llm: bool = True) -> dict[str, Any]:
        from cascade.uncertainty.features import compute_features

        names = self.labels.names
        k = self.cfg.llm.top_k
        t0 = time.perf_counter()
        with self.lock:
            logits = self.s1.predict_logits([text])
        s1_ms = (time.perf_counter() - t0) * 1000
        f = compute_features(logits, self.cal.temperature, k)
        topk = [int(x) for x in f.topk[0]]
        probs = [float(f.probs[0, x]) for x in topk]
        conf, s1_label = float(f.max_prob[0]), int(f.pred[0])
        trace: dict[str, Any] = {
            "text": text,
            "tau": self.cal.tau,
            "temperature": self.cal.temperature,
            "s1": {
                "label": names[s1_label],
                "conf": conf,
                "margin": float(f.margin[0]),
                "topk": [names[i] for i in topk],
                "probs": probs,
                "latency_ms": s1_ms,
            },
            "escalated": conf < self.cal.tau,
        }
        if not trace["escalated"]:
            trace["decision"] = {"route": "s1", "label": names[s1_label]}
            return trace
        if not use_llm:
            trace["llm"] = None
            trace["decision"] = {"route": "human", "label": None, "reason": "no_llm"}
            return trace
        item_id = "web_" + sha256_text(text)[:12]
        try:
            r = self.s2.classify(item_id, text, topk, mode="candidates")
        except Exception as exc:  # LLM down: say so, don't crash the demo
            trace["llm"] = {"error": str(exc)}
            trace["decision"] = {"route": "human", "label": None, "reason": "llm_unavailable"}
            return trace
        sample = r.samples[0] if r.samples else None
        llm_p = probs[topk.index(r.label)] if r.label in topk else None
        fused, score = fusion_decision(
            s1_label,
            conf,
            r.label if llm_p is not None else None,
            llm_p,
            self.cfg.llm.fusion_weight,
        )
        trace["llm"] = {
            "model": self.cfg.llm.model,
            "candidates": [names[c] for c in r.candidates],
            "label": names[r.label] if r.label is not None else None,
            "none_of_these": r.none_of_these,
            "valid": r.valid,
            "confidence": r.confidence,
            "rationale": r.rationale,
            "latency_ms": r.latency_ms,
            "cached": bool(sample.cached) if sample else False,
        }
        agree = r.label is not None and r.label == s1_label
        self_ok = r.valid and not r.none_of_these and r.confidence != "low"
        trace["rules"] = {
            "self_confidence": {"label": names[r.label] if self_ok else None},
            "agreement": {"label": names[r.label] if agree else None},
            "fusion": {"label": names[fused] if fused is not None else None, "score": score},
        }
        rule = self.cfg.llm.trust_rule
        chosen = trace["rules"][rule]["label"]
        trace["decision"] = {
            "route": "llm" if chosen else "human",
            "label": chosen,
            "rule": rule,
        }
        return trace


class Handler(SimpleHTTPRequestHandler):
    """Static files from app/web (+ /design/*) and the JSON API."""

    service: CascadeService | None = None

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/design/"):
            return str(ROOT / "design" / Path(clean).name)
        return super().translate_path(path)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")  # always serve the latest app files
        super().end_headers()

    def log_message(self, fmt: str, *args: Any) -> None:  # quieter console
        if "/api/" in (args[0] if args else ""):
            log.info(fmt, *args)

    def _json(self, code: int, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/api/health"):
            self._json(200, {"ok": True, "live": self.service is not None})
            return
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        if not self.path.startswith("/api/classify"):
            self._json(404, {"error": "not found"})
            return
        if self.service is None:
            self._json(503, {"error": "live classification disabled"})
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(n) or b"{}")
            text = str(payload.get("text", "")).strip()[:500]
            if not text:
                self._json(400, {"error": "empty message"})
                return
            self._json(200, self.service.classify(text, bool(payload.get("use_llm", True))))
        except Exception as exc:  # report, keep serving
            log.exception("classify failed")
            self._json(500, {"error": str(exc)})


def serve(cfg: Config, port: int = 8000, live: bool = True) -> None:
    """Serve the web app on http://127.0.0.1:<port>/ (Ctrl-C to stop)."""
    Handler.service = CascadeService(cfg) if live else None
    httpd = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(WEB_DIR)))
    log.info("BankCascade web app on http://127.0.0.1:%d/ (live=%s)", port, live)
    httpd.serve_forever()
