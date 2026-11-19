"""SQLite storage for escalated items (learning-loop buffer) and the human queue.

Schema: TECHNICAL_SPEC §9.1. ``gold_label`` is stored for analysis only; selection code
must never read it unless ``loop.label_source == "gold"``.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

from cascade.pipeline.cascade import Decision
from cascade.routing.router import Route

_SCHEMA = """
CREATE TABLE IF NOT EXISTS escalations (
  id TEXT, round INTEGER, text TEXT,
  s1_label INTEGER, s1_conf REAL, s1_margin REAL, s1_entropy REAL, s1_topk TEXT,
  llm_label INTEGER, llm_labels TEXT, llm_valid INTEGER, llm_trusted INTEGER,
  llm_rationale TEXT, route TEXT, gold_label INTEGER,
  selected INTEGER DEFAULT 0, run_id TEXT,
  PRIMARY KEY (id, run_id)
);
CREATE TABLE IF NOT EXISTS human_queue (
  id TEXT, round INTEGER, text TEXT, reason TEXT, run_id TEXT,
  PRIMARY KEY (id, run_id)
);
"""


class Buffer:
    """Thin wrapper around ``artifacts/buffer.sqlite``."""

    def __init__(self, path: Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.executescript(_SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def add(
        self,
        decisions: list[Decision],
        round_: int,
        run_id: str,
        gold: dict[str, int] | None = None,
    ) -> int:
        """Store every escalated decision (route LLM or HUMAN); deferred ones also go to the
        human queue. Returns the number of escalations stored."""
        gold = gold or {}
        esc = [d for d in decisions if d.route != Route.S1]
        self.conn.executemany(
            "INSERT OR REPLACE INTO escalations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,?)",
            [
                (
                    d.id,
                    round_,
                    d.text,
                    d.s1_label,
                    d.s1_conf,
                    d.s1_margin,
                    d.s1_entropy,
                    json.dumps(d.s1_topk),
                    d.llm_label,
                    json.dumps(d.llm_labels),
                    None if d.llm_valid is None else int(d.llm_valid),
                    None if d.llm_trusted is None else int(d.llm_trusted),
                    d.llm_rationale,
                    Route(d.route).value,
                    gold.get(d.id),
                    run_id,
                )
                for d in esc
            ],
        )
        self.conn.executemany(
            "INSERT OR REPLACE INTO human_queue VALUES (?,?,?,?,?)",
            [(d.id, round_, d.text, d.defer_reason, run_id) for d in esc if d.route == Route.HUMAN],
        )
        self.conn.commit()
        return len(esc)

    def escalations(self, run_id: str, round_: int | None = None) -> pd.DataFrame:
        """Escalation rows for a run (optionally one round)."""
        query = "SELECT * FROM escalations WHERE run_id = ?"
        params: list[object] = [run_id]
        if round_ is not None:
            query += " AND round = ?"
            params.append(round_)
        df = pd.read_sql_query(query, self.conn, params=params)
        for col in ("s1_topk", "llm_labels"):
            df[col] = df[col].map(json.loads)
        return df

    def mark_selected(self, ids: list[str], run_id: str) -> None:
        self.conn.executemany(
            "UPDATE escalations SET selected = 1 WHERE id = ? AND run_id = ?",
            [(i, run_id) for i in ids],
        )
        self.conn.commit()

    def human_queue(self, run_id: str) -> pd.DataFrame:
        return pd.read_sql_query(
            "SELECT * FROM human_queue WHERE run_id = ?", self.conn, params=[run_id]
        )
