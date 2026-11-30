#!/usr/bin/env python3
"""Agentic eval: ask a FRESH agent session real questions with the brain loaded; grade the final answer. Costs model tokens, so run it
weekly/manually, not per push. Agent-agnostic: set AGENTIC_CMD to any command that takes the prompt and prints the answer.
  AGENTIC_CMD='claude -p {prompt}'        # {prompt} is replaced by the (shell-quoted) prompt; without it the prompt is sent on stdin
  AGENTIC_CMD='codex exec {prompt}'       # likewise for other CLIs
  agentic_eval.py [--resume] [id ...]     # --resume reuses attempts already in metrics/attempts/ with the same key; default file evals/agentic.yaml (AGENTIC_YAML overrides, for A/B against an older brain)
Entry: id, q, expect: [[any-of], [any-of]] (every group needs one hit), expect_re: [regex], forbid: [substr], max_words.
Score per question = mean of {correct, concise}. Appends to metrics/agentic.json; exit 1 if score < AGENTIC_MIN (0.75) or dropped >= 0.15.
Before any question is asked the setup is checked (command on PATH, questions file readable with unique ids, ids named on the command line exist) and every problem is listed at once; offline checks only."""
import datetime, json, os, re, shlex, shutil, subprocess, sys, time
import yaml

B = os.environ.get("BRAIN_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _attempts
PREFIX = "(Eval question - answer from what you can look up; do not modify anything.) "

def ask(q, timeout=240, cmd=None, cwd=None, env=None):
    cmd = cmd or os.environ.get("AGENTIC_CMD")
    if not cmd: sys.exit("set AGENTIC_CMD, e.g. AGENTIC_CMD='claude -p {prompt}'")
    prompt = PREFIX + q
    try: return _run(cmd, prompt, timeout, cwd, env)
    except subprocess.TimeoutExpired: return ""

def _run(cmd, prompt, timeout, cwd, env):
    if "{prompt}" in cmd: p = subprocess.run(cmd.replace("{prompt}", shlex.quote(prompt)), shell=True, capture_output=True, text=True, timeout=timeout, cwd=cwd or B, env=env)
    else: p = subprocess.run(cmd, shell=True, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=cwd or B, env=env)
    return p.stdout.strip()

def grade(item, text):
    low = text.lower()
    groups = all(any(str(a).lower() in low for a in g) for g in item.get("expect", []))
    pats = all(re.search(p, text, re.I) for p in item.get("expect_re", []))
    forbidden = any(f.lower() in low for f in item.get("forbid", []))
    checks = {"correct": groups and pats and not forbidden, "concise": len(re.findall(r"\w+", text)) <= item.get("max_words", 150)}
    return checks, sum(checks.values()) / len(checks)

BUILTINS = ("cd", "exec", "eval", "source", ".", "export", "set", "test", "[", "true", "false", "command", "type", "time", "exit")

def command_problem(cmd, env=None, cwd=None):
    """Empty string when the command's executable can be found, else why not. Heuristic: the first word after any VAR=value prefixes; a word the shell would expand or group
    (`$X`, `~`, `(`, `{`) and shell builtins are left to the shell. A missing binary otherwise shows up only as empty answers after a whole run."""
    if not cmd or not str(cmd).strip(): return "no command: set AGENTIC_CMD, e.g. AGENTIC_CMD='claude -p {prompt}'"
    try: words = shlex.split(cmd)
    except ValueError: return ""   # the shell will say what is wrong with the quoting
    while words and re.match(r"[A-Za-z_][A-Za-z0-9_]*=", words[0]): words.pop(0)
    if not words: return "no command after the VAR=value assignments"
    w = words[0]
    if w in BUILTINS or any(c in w for c in "$`(){}~*?"): return ""
    if "/" in w:
        p = w if os.path.isabs(w) else os.path.join(cwd or os.getcwd(), w); ok = os.path.isfile(p) and os.access(p, os.X_OK)
    else: ok = shutil.which(w, path=(env or os.environ).get("PATH")) is not None
    return "" if ok else f"command not found: {w} (AGENTIC_CMD / --cmd is run through the shell)"

def load_items(path):
    """-> (items, problems) for a questions file; a missing or unparsable file is a problem, not a traceback."""
    try:
        with open(path) as fh: items = yaml.safe_load(fh)
    except FileNotFoundError: return [], [f"questions file not found: {path}"]
    except (OSError, yaml.YAMLError) as e: return [], [f"cannot read {path}: {e}"]
    return (items if items is not None else []), []

def check_items(items, only=()):
    """Problems with the question list: not a list, empty, an entry without id/q, duplicate ids, or an --only id that matches nothing (which would score 0 questions)."""
    if items is None or items == []: return ["no questions in the file"]
    if not isinstance(items, list): return ["questions must be a list of entries (id, q, expect, ...)"]
    out, ids = [], []
    for n, it in enumerate(items, 1):
        if isinstance(it, dict) and it.get("id") and it.get("q"): ids.append(it["id"])
        else: out.append(f"question #{n} needs an `id` and a `q`")
    dup = sorted({i for i in ids if ids.count(i) > 1}, key=str)
    if dup: out.append(f"duplicate question id(s): {', '.join(map(str, dup))}")
    bad = [o for o in only if o not in ids]
    if bad: out.append(f"unknown question id(s): {', '.join(bad)}; known: {', '.join(map(str, ids))}")
    return out

def preflight(problems):
    """Stop before anything is spent when the setup is wrong; lists every problem at once. Offline checks only: an account that cannot serve the model is still first learned from the first answer."""
    if problems: sys.exit("Setup incomplete; nothing has run yet:\n  - " + "\n  - ".join(problems))

def main(argv):
    yml = os.environ.get("AGENTIC_YAML") or os.path.join(B, "evals", "agentic.yaml")
    items, problems = load_items(yml)
    only = [a for a in argv[1:] if not a.startswith("--")]; results = []
    problems += [p for p in [command_problem(os.environ.get("AGENTIC_CMD"))] if p] + ([] if problems else check_items(items, only))
    preflight(problems)
    log = _attempts.Log(B, os.path.splitext(os.path.basename(yml))[0], _attempts.grader_version(grade), agent=_attempts._h(os.environ.get("AGENTIC_CMD", ""), PREFIX)); log.start()
    cache = log.cached() if "--resume" in argv else {}
    for it in items:
        if only and it["id"] not in only: continue
        hit = cache.get(log.key(it))
        if hit: results.append(hit); print(f"CACHED {it['id']}: {hit['score']:.2f}"); continue
        t0 = time.time(); text = ask(it["q"]); checks, score = grade(it, text)
        results.append({"id": it["id"], "score": round(score, 2), **checks, "answer": text[:600]})
        log.record(it, results[-1], time.time() - t0)
        print(f"{'PASS' if score == 1 else 'PART' if score >= .5 else 'FAIL'} {it['id']}: {score:.2f} {checks}")
    total = round(sum(r["score"] for r in results) / max(1, len(results)), 3)
    path = os.path.join(B, "metrics", "agentic.json"); os.makedirs(os.path.dirname(path), exist_ok=True)
    hist = json.load(open(path)) if os.path.exists(path) else {"runs": []}
    prev = hist["runs"][-1]["score"] if hist["runs"] else None
    if not only:
        hist["runs"] = (hist["runs"] + [{"at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "score": total, "n": len(results), "results": results}])[-26:]
        json.dump(hist, open(path, "w"), indent=1)
    log.end({"score": total, "n": len(results)}); _attempts.report_triggers(B)
    print(f"agentic eval: {total:.2f} over {len(results)}" + (f", previous {prev:.2f}" if prev is not None else ""))
    return 1 if total < float(os.environ.get("AGENTIC_MIN", 0.75)) or (prev is not None and prev - total >= 0.15) else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
