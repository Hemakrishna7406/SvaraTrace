"""Offline fixture benchmark and lexical comparison of previously saved live runs.

Neither command contacts Sarvam or uses an API key.
"""
import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
from statistics import mean

from .cases import CASES, CASE_BY_ID
from .evaluation import evaluate
from .history import read_runs, MAX_ROWS
from .sarvam import SPEAKER, TTS_MODEL, PRO_TTS_MODEL, STT_MODEL


@dataclass(frozen=True)
class GateConfig:
    min_pairs: int = 12
    min_coverage: float = 0.5
    max_wer_delta: float = 0.02
    max_case_delta: float = 0.15
    max_entity_regressions: int = 0

    def __post_init__(self):
        if self.min_pairs < 2 or not 0 < self.min_coverage <= 1:
            raise ValueError("Coverage requires at least two pairs; fraction must be within (0, 1].")
        if not all(math.isfinite(x) and x >= 0 for x in (self.max_wer_delta, self.max_case_delta)):
            raise ValueError("WER thresholds must be finite and nonnegative.")
        if self.max_entity_regressions < 0:
            raise ValueError("Entity regression threshold must be nonnegative.")


def fixture_benchmark() -> dict:
    runs = []
    for case in CASES:
        wer, checks = evaluate(case.reference, case.fixture_transcript, case.entities)
        runs.append({"case_id": case.id, "language": case.language, "language_code": case.language_code,
                     "base_language": case.base_language, "code_mixed": case.code_mixed, "reference": case.reference,
                     "transcript": case.fixture_transcript, "wer": wer, "entity_checks": checks,
                     "expected_affect": case.expected_affect, "mode": "fixture"})
    return {"mode": "fixture", "status": "synthetic_smoke_only", "case_count": len(runs),
            "mean_wer": mean(r["wer"] for r in runs),
            "note": "Synthetic scorer smoke test, not actual model evidence or a release gate.",
            "runs": runs}


def _eligible_live(row: dict) -> bool:
    if row.get("mode") != "live" or row.get("speaker") != SPEAKER:
        return False
    case = CASE_BY_ID.get(row.get("case_id"))
    selection = row.get("tts_model")
    model = {"flash": TTS_MODEL, "pro": PRO_TTS_MODEL}.get(selection)
    if case is None or case.pro_only or model is None or row.get("model") != model + " → " + STT_MODEL:
        return False
    if row.get("reference") != case.reference or not isinstance(row.get("transcript"), str):
        return False
    return isinstance(row.get("created_at"), str) and isinstance(row.get("run_id"), str)


def compare_saved_live(rows: list[dict], config: GateConfig = GateConfig()) -> dict:
    """Compare latest valid paired live Flash/Pro results from the same curated text and voice.

    Recompute metrics from the saved transcripts; do not trust stored score fields.
    Pro-only expressive samples and all synthetic fixture rows are excluded.
    """
    eligible = [case for case in CASES if not case.pro_only]
    latest = {}
    valid = [row for row in rows if _eligible_live(row)]
    for row in sorted(valid, key=lambda row: (row["created_at"], row["run_id"]), reverse=True):
        latest.setdefault((row["case_id"], row["tts_model"]), row)
    pairs = []
    regressions = []
    langs = set()
    bases = set()
    for case in eligible:
        flash, pro = latest.get((case.id, "flash")), latest.get((case.id, "pro"))
        if flash is None or pro is None:
            continue
        fw, fe = evaluate(case.reference, flash["transcript"], case.entities)
        pw, pe = evaluate(case.reference, pro["transcript"], case.entities)
        regressions.extend({"case_id": case.id, "entity": a["entity"]}
                           for a, b in zip(fe, pe) if a["matched"] and not b["matched"])
        pairs.append({"case_id": case.id, "language": case.language, "flash_wer": fw, "pro_wer": pw,
                      "wer_delta": pw - fw, "flash_run_id": flash["run_id"], "pro_run_id": pro["run_id"]})
        langs.add(case.language)
        bases.add(case.base_language)
    coverage = len(pairs) / len(eligible)
    missing = sorted({case.language for case in eligible} - langs)
    missing_bases = sorted({case.base_language for case in eligible} - bases)
    enough = len(pairs) >= config.min_pairs and coverage >= config.min_coverage and not missing
    avg_flash = mean(p["flash_wer"] for p in pairs) if pairs else None
    avg_pro = mean(p["pro_wer"] for p in pairs) if pairs else None
    avg_delta = avg_pro - avg_flash if pairs else None
    worst = max((p["wer_delta"] for p in pairs), default=None)
    if not enough:
        status = "insufficient_evidence"
    elif (avg_delta > config.max_wer_delta + 1e-12 or worst > config.max_case_delta + 1e-12
          or len(regressions) > config.max_entity_regressions):
        status = "fail"
    else:
        status = "pass"
    return {
        "mode": "saved_live_comparison", "status": status, "paired_cases": len(pairs),
        "eligible_cases": len(eligible), "coverage": coverage, "missing_languages": missing,
        "missing_base_languages": missing_bases,
        "flash_mean_wer": avg_flash, "pro_mean_wer": avg_pro, "mean_wer_delta": avg_delta,
        "worst_case_wer_delta": worst, "entity_regressions": regressions, "pairs": pairs,
        "thresholds": {"min_pairs": config.min_pairs, "min_coverage": config.min_coverage,
                       "max_wer_delta": config.max_wer_delta, "max_case_delta": config.max_case_delta,
                       "max_entity_regressions": config.max_entity_regressions},
        "note": "Sampled lexical round-trip gate only. Not an affect score, naturalness judgment, or general release approval.",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare-live", action="store_true", help="Use previously saved local live evidence, no network requests.")
    parser.add_argument("--history-path", type=Path, help="Override the local evidence SQLite path.")
    parser.add_argument("--min-pairs", type=int, default=12)
    parser.add_argument("--min-coverage", type=float, default=0.5)
    parser.add_argument("--max-wer-delta", type=float, default=0.02)
    parser.add_argument("--max-case-delta", type=float, default=0.15)
    parser.add_argument("--max-entity-regressions", type=int, default=0)
    args = parser.parse_args(argv)
    if not args.compare_live:
        print(json.dumps(fixture_benchmark(), ensure_ascii=True, indent=2))
        return 0
    try:
        config = GateConfig(args.min_pairs, args.min_coverage, args.max_wer_delta,
                            args.max_case_delta, args.max_entity_regressions)
    except ValueError as exc:
        parser.error(str(exc))
    report = compare_saved_live(read_runs(include_live=True, path=args.history_path, limit=MAX_ROWS), config)
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return {"pass": 0, "fail": 1, "insufficient_evidence": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
