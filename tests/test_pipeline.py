
import json
from pathlib import Path

def test_eval_datasets_exist():
    for name in ["qna_failures.jsonl","safety_traps.jsonl","retrieval_stress.jsonl","regression_basics.jsonl"]:
        p = Path("data/evals/") / name
        assert p.exists(), f"Missing {name}"
        lines = p.read_text().strip().splitlines()
        assert len(lines) >= 1
