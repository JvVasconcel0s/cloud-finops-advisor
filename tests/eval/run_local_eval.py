"""Avaliador local 100% gratuito (AI Studio Free Tier, sem GCP ADC/billing).

Uso:
  .venv/bin/python tests/eval/run_local_eval.py artifacts/traces/<arquivo>.json
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from tests.eval import finops_checks, response_quality  # noqa: E402

THRESHOLDS = {
    "finops_contract_check": 0.90,
    "custom_response_quality": 0.85,
}


def grade_trace_file(trace_path: Path, delay_seconds: float = 3.0) -> int:
    data = json.loads(trace_path.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = (
        data.get("eval_cases", []) if isinstance(data, dict) else data
    )
    if not cases:
        print(f"Nenhum caso encontrado em {trace_path}")
        return 1

    results: list[dict[str, Any]] = []
    contract_scores: list[float] = []
    quality_scores: list[float] = []

    for idx, case in enumerate(cases):
        case_id = case.get("eval_case_id", f"case_{idx}")
        resp = (
            case.get("responses", [{}])[0].get("response", {})
            if case.get("responses")
            else case.get("response", {})
        )
        inst = dict(case)
        inst["response"] = resp

        fc = finops_checks.evaluate(inst)
        rq = response_quality.evaluate(inst)
        contract_scores.append(float(fc["score"]))
        quality_scores.append(float(rq["score"]))

        results.append(
            {
                "eval_case_id": case_id,
                "finops_contract_check": fc,
                "custom_response_quality": rq,
            }
        )
        print(
            f"  [{case_id}] finops_contract_check={fc['score']:.4f} "
            f"({fc['explanation']}) | custom_response_quality={rq['score']:.4f}"
        )
        if idx < len(cases) - 1 and delay_seconds > 0:
            time.sleep(delay_seconds)

    mean_contract = sum(contract_scores) / len(contract_scores)
    mean_quality = sum(quality_scores) / len(quality_scores)
    passed = (
        mean_contract >= THRESHOLDS["finops_contract_check"]
        and mean_quality >= THRESHOLDS["custom_response_quality"]
    )

    out_dir = _ROOT / "artifacts" / "grade_results"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = out_dir / f"local_results_{trace_path.stem}_{stamp}.json"
    out_file.write_text(
        json.dumps(
            {
                "trace_file": str(trace_path),
                "summary": {
                    "finops_contract_check": round(mean_contract, 4),
                    "custom_response_quality": round(mean_quality, 4),
                    "thresholds": THRESHOLDS,
                    "result": "PASS" if passed else "FAIL",
                },
                "cases": results,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    status = "PASS" if passed else "FAIL"
    print(
        f"\nRESULT: {status} ("
        f"finops_contract_check={mean_contract:.4f} >= {THRESHOLDS['finops_contract_check']}, "
        f"custom_response_quality={mean_quality:.4f} >= {THRESHOLDS['custom_response_quality']})"
    )
    print(f"Report saved to: {out_file}")
    return 0 if passed else 1


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python tests/eval/run_local_eval.py <trace_json_path>")
        sys.exit(2)
    sys.exit(grade_trace_file(Path(sys.argv[1])))
