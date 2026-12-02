#!/usr/bin/env python3
"""Score ratchet for the deterministic evals: a change may raise the scores in evals/baseline.json, never lower them.
  ratchet.py                          print measured scores next to the baseline
  ratchet.py --check [--baseline P]   exit 1 if any measured count is below the baseline's (P defaults to evals/baseline.json; in CI P is main's copy)
  ratchet.py --update [--force]       write evals/baseline.json; refuses to lower any count unless --force (a human reset)
Counts, not rates: adding a question that fails changes nothing, adding one that passes raises the count, and deleting or weakening a question that
passed lowers it. That is what stops an edit from "improving" a score by shrinking the eval. No baseline file = nothing to ratchet (exit 0).
Metrics: eval_must_passed, eval_coverage_passed (evals/questions.yaml), recall_at1_hits, recall_at5_hits (evals/recall.yaml). Env: BRAIN_DIR."""
import json, os, sys
import yaml

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
B = os.environ.get("BRAIN_DIR") or os.path.dirname(HERE)
import eval_run, recall_eval

BASELINE = os.path.join(B, "evals", "baseline.json")


def recall_hits(ranks):
    """1-based ranks (None = not found) -> (hits at rank 1, hits within the top 5)."""
    return sum(1 for r in ranks if r == 1), sum(1 for r in ranks if r is not None and r <= 5)


def measure():
    """-> {"metrics": {name: int}, "totals": {name: int}} (totals are informational, never compared). Measures the brain at B."""
    b = B
    res = eval_run.run(os.path.join(b, "evals", "questions.yaml"))
    must = [r for r in res if r["tier"] == "must"]; cov = [r for r in res if r["tier"] not in ("must", "skip")]
    ranks = [r["rank"] for r in recall_eval.run(yaml.safe_load(open(os.path.join(b, "evals", "recall.yaml"))) or [], brain_dir=b)]
    at1, at5 = recall_hits(ranks)
    return {"metrics": {"eval_must_passed": sum(r["pass"] for r in must), "eval_coverage_passed": sum(r["pass"] for r in cov), "recall_at1_hits": at1, "recall_at5_hits": at5},
            "totals": {"eval_must": len(must), "eval_coverage": len(cov), "recall": len(ranks)}}


def regressions(measured, baseline):
    """[(metric, baseline, measured)] for every metric in the baseline that the measurement is below. A missing measured metric counts as 0."""
    return [(k, v, measured.get(k, 0)) for k, v in sorted(baseline.items()) if measured.get(k, 0) < v]


def merged(measured, baseline):
    """The baseline after a raise-only update: per metric, the larger of the two."""
    return {k: max(measured.get(k, 0), baseline.get(k, 0)) for k in sorted(set(measured) | set(baseline))}


def load(path):
    return json.load(open(path)) if os.path.exists(path) else None


def main(argv):
    path = argv[argv.index("--baseline") + 1] if "--baseline" in argv else BASELINE
    base = load(path); now = measure()
    print(f"{'metric':24} {'baseline':>9} {'measured':>9}")
    for k in sorted(set(now["metrics"]) | set((base or {}).get("metrics", {}))):
        print(f"{k:24} {str(((base or {}).get('metrics') or {}).get(k, '-')):>9} {now['metrics'].get(k, 0):>9}")
    if "--update" in argv:
        old = (load(BASELINE) or {}).get("metrics", {})
        bad = regressions(now["metrics"], old)
        if bad and "--force" not in argv:
            print("refusing to lower the baseline:", ", ".join(f"{k} {a}->{b}" for k, a, b in bad), "(use --force for a deliberate reset)"); return 1
        metrics = now["metrics"] if "--force" in argv else merged(now["metrics"], old)
        json.dump({"version": 1, "metrics": metrics, "totals": now["totals"]}, open(BASELINE, "w"), indent=1, sort_keys=True); open(BASELINE, "a").write("\n")
        print(f"wrote {os.path.relpath(BASELINE, B)}"); return 0
    if "--check" in argv:
        if base is None: print(f"no baseline at {path}: nothing to ratchet"); return 0
        bad = regressions(now["metrics"], base.get("metrics", {}))
        for k, a, b in bad: print(f"REGRESSION {k}: baseline {a}, measured {b}")
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
