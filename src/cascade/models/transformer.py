"""System 1: DistilBERT fine-tuning and inference (FR-S2).

Plain PyTorch loop (no ``Trainer``) so it behaves the same on CUDA (desktop GTX 1660),
MPS (Apple M1) and CPU. Early stopping uses a dev slice of Train, never Calibration.
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Self

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_linear_schedule_with_warmup,
)

from cascade.config import S1Config
from cascade.utils import get_device, get_logger

log = get_logger(__name__)


class TransformerClassifier:
    """Fine-tuned encoder (default ``distilbert-base-uncased``) with a 77-way head."""

    def __init__(self, cfg: S1Config, n_labels: int, seed: int = 42) -> None:
        self.cfg = cfg
        self.n_labels = n_labels
        self.seed = seed
        self.device = get_device(cfg.device)
        self.tokenizer = AutoTokenizer.from_pretrained(cfg.pretrained)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            cfg.pretrained, num_labels=n_labels
        ).to(self.device)
        self.history: list[dict[str, float]] = []
        if self.device == "cuda":
            log.info(
                "Training on CUDA: %s (AMP %s)",
                torch.cuda.get_device_name(0),
                "on" if cfg.amp else "off",
            )
        else:
            log.info("Training on %s", self.device)

    # ------------------------------------------------------------------ helpers
    def _encode(self, texts: list[str]) -> tuple[torch.Tensor, torch.Tensor]:
        enc = self.tokenizer(
            texts,
            padding="max_length",
            truncation=True,
            max_length=self.cfg.max_length,
            return_tensors="pt",
        )
        return enc["input_ids"], enc["attention_mask"]

    def _autocast(self) -> torch.autocast:
        enabled = self.cfg.amp and self.device == "cuda"
        return torch.autocast(device_type="cuda", dtype=torch.float16, enabled=enabled)

    def to(self, device: str) -> Self:
        """Move the model (e.g. to ``cpu`` for latency measurement)."""
        self.device = device
        self.model.to(device)
        return self

    # --------------------------------------------------------------- training
    def fit(
        self,
        texts: list[str],
        labels: list[int],
        dev_texts: list[str] | None = None,
        dev_labels: list[int] | None = None,
    ) -> None:
        """Fine-tune; keep the epoch with the lowest dev loss (patience from config)."""
        torch.manual_seed(self.seed)
        ids, mask = self._encode(texts)
        y = torch.tensor(labels, dtype=torch.long)
        generator = torch.Generator().manual_seed(self.seed)
        loader = DataLoader(
            TensorDataset(ids, mask, y),
            batch_size=self.cfg.batch_size,
            shuffle=True,
            generator=generator,
        )
        steps = len(loader) * self.cfg.epochs
        optim = torch.optim.AdamW(
            self.model.parameters(), lr=self.cfg.lr, weight_decay=self.cfg.weight_decay
        )
        sched = get_linear_schedule_with_warmup(
            optim, math.ceil(self.cfg.warmup_ratio * steps), steps
        )
        scaler = torch.amp.GradScaler("cuda", enabled=self.cfg.amp and self.device == "cuda")

        best_loss, best_state, bad_epochs = math.inf, None, 0
        for epoch in range(1, self.cfg.epochs + 1):
            self.model.train()
            total = 0.0
            for b_ids, b_mask, b_y in loader:
                b_ids, b_mask, b_y = (t.to(self.device) for t in (b_ids, b_mask, b_y))
                optim.zero_grad(set_to_none=True)
                with self._autocast():
                    loss = self.model(input_ids=b_ids, attention_mask=b_mask, labels=b_y).loss
                scaler.scale(loss).backward()
                scaler.step(optim)
                scaler.update()
                sched.step()
                if not torch.isfinite(loss):
                    raise FloatingPointError(
                        "Loss became NaN/inf. On GTX 16xx GPUs fp16 can overflow: rerun with "
                        "--set s1.amp=false"
                    )
                total += loss.item() * len(b_y)
            record = {"epoch": epoch, "train_loss": total / len(y)}

            if dev_texts is not None and dev_labels is not None:
                dev_logits = self.predict_logits(dev_texts)
                dev_y = np.asarray(dev_labels)
                dev_loss = float(
                    torch.nn.functional.cross_entropy(
                        torch.from_numpy(dev_logits), torch.from_numpy(dev_y)
                    )
                )
                record |= {
                    "dev_loss": dev_loss,
                    "dev_acc": float((dev_logits.argmax(1) == dev_y).mean()),
                }
                if dev_loss < best_loss:
                    best_loss, bad_epochs = dev_loss, 0
                    best_state = copy.deepcopy(self.model.state_dict())
                else:
                    bad_epochs += 1
            self.history.append(record)
            log.info("epoch %s", {k: round(v, 4) for k, v in record.items()})
            if bad_epochs >= self.cfg.patience:
                log.info("Early stopping after epoch %d", epoch)
                break

        if best_state is not None:
            self.model.load_state_dict(best_state)

    # -------------------------------------------------------------- inference
    @torch.no_grad()
    def predict_logits(self, texts: list[str]) -> np.ndarray:
        """(N, n_labels) float64 logits."""
        self.model.eval()
        out = []
        for start in range(0, len(texts), self.cfg.eval_batch_size):
            ids, mask = self._encode(texts[start : start + self.cfg.eval_batch_size])
            with self._autocast():
                logits = self.model(
                    input_ids=ids.to(self.device), attention_mask=mask.to(self.device)
                ).logits
            out.append(logits.float().cpu().numpy())
        if not out:
            return np.zeros((0, self.n_labels))
        return np.concatenate(out).astype(np.float64)

    # ------------------------------------------------------------ persistence
    def save(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self.model.save_pretrained(path)
        self.tokenizer.save_pretrained(path)
        meta = {
            "cfg": self.cfg.model_dump(mode="json"),
            "n_labels": self.n_labels,
            "seed": self.seed,
            "history": self.history,
        }
        (path / "cascade_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path, device: str | None = None) -> Self:
        meta = json.loads((path / "cascade_meta.json").read_text(encoding="utf-8"))
        cfg = S1Config.model_validate(meta["cfg"])
        obj = cls.__new__(cls)
        obj.cfg = cfg
        obj.n_labels = meta["n_labels"]
        obj.seed = meta["seed"]
        obj.history = meta["history"]
        obj.device = device or get_device(cfg.device)
        obj.tokenizer = AutoTokenizer.from_pretrained(path)
        obj.model = AutoModelForSequenceClassification.from_pretrained(path).to(obj.device)
        return obj
