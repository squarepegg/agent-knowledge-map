#!/usr/bin/env python3
"""Are the Claude Code hooks well formed? A malformed `hooks` block is not an error at load: the hook just never fires, so a done-gate or
guard that looks installed protects nothing. Read-only, offline, deterministic (idea from google-research/harness2 tree.check_hooks).
  hooks_check.py [FILE ...] [--json]
FILE: a settings.json or a plugin hooks.json. Default: the ones that exist of ~/.claude/settings.json, ./.claude/settings.json,
./.claude/settings.local.json, ./hooks/hooks.json. Exit 1 if any ERROR (warnings do not fail), 2 on a usage error.
ERROR: bad JSON/shape, event name with the wrong case, hook without `type`, a command hook without `command`, `timeout` not a positive number,
a `matcher` that is not a valid regex, an absolute script path in `command` that does not exist. WARN: an event or hook type this script does not know
(the harness may be newer than the list). `*` and an empty matcher mean "everything". Paths with a variable or a relative path are not checked."""
import json, os, re, shlex, sys

EVENTS = ("PreToolUse", "PostToolUse", "PostToolUseFailure", "UserPromptSubmit", "Notification", "Stop", "SubagentStart", "SubagentStop",
          "PreCompact", "SessionStart", "SessionEnd", "PermissionRequest")
TYPES = ("command", "prompt", "agent")
ASSIGN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")


def add(out, file, level, where, msg):
    out.append({"file": file, "level": level, "where": where, "msg": msg})


def script_of(command, home):
    """The first absolute path among the first four words after leading VAR=value assignments, else None. Interpreter options such as `-W ignore` are skipped."""
    try: words = shlex.split(command)
    except ValueError: return None   # the shell will say what is wrong with the quoting
    while words and ASSIGN.match(words[0]): words.pop(0)
    for w in words[:4]:
        if "$" in w: return None
        if w == "-c": return None
        w = w.replace("~", home, 1) if w.startswith("~/") else w
        if w.startswith("/"): return w
    return None


def check_hook(h, where, file, home, out):
    if not isinstance(h, dict): return add(out, file, "error", where, "hook must be an object")
    t = h.get("type")
    if not isinstance(t, str) or not t: add(out, file, "error", where, "hook needs a `type`")
    elif t not in TYPES: add(out, file, "warn", where, f"hook type {t!r} is not one this check knows ({', '.join(TYPES)})")
    if "timeout" in h:
        v = h["timeout"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0: add(out, file, "error", where, f"`timeout` must be a positive number, got {v!r}")
    if t == "command":
        c = h.get("command")
        if not isinstance(c, str) or not c.strip(): return add(out, file, "error", where, "command hook needs a non-empty `command`")
        p = script_of(c, home)
        if p and not os.path.exists(p): add(out, file, "error", where, f"script not found: {p}")


def check_doc(doc, file, home=None):
    """-> findings for one parsed settings/hooks document, in document order."""
    home = home or os.path.expanduser("~"); out = []
    if not isinstance(doc, dict): add(out, file, "error", "", "top level must be an object"); return out
    hooks = doc.get("hooks")
    if hooks is None: return out
    if not isinstance(hooks, dict): add(out, file, "error", "hooks", "`hooks` must be an object mapping an event to a list"); return out
    low = {e.lower(): e for e in EVENTS}
    for ev, groups in hooks.items():
        if ev not in EVENTS:
            if ev.lower() in low: add(out, file, "error", ev, f"event {ev!r} has the wrong case: use {low[ev.lower()]}")
            else: add(out, file, "warn", ev, f"unknown event {ev!r}; known: {', '.join(EVENTS)}")
        if not isinstance(groups, list): add(out, file, "error", ev, f"{ev} must be a list of entries"); continue
        for i, g in enumerate(groups):
            w = f"{ev}[{i}]"
            if not isinstance(g, dict) or not isinstance(g.get("hooks"), list): add(out, file, "error", w, "entry needs a `hooks` list"); continue
            m = g.get("matcher")
            if m is not None:
                if not isinstance(m, str): add(out, file, "error", w, "`matcher` must be a string")
                elif m != "*":
                    try: re.compile(m)
                    except re.error as e: add(out, file, "error", w, f"`matcher` {m!r} is not a valid regex: {e}")
            for j, h in enumerate(g["hooks"]): check_hook(h, f"{w}.hooks[{j}]", file, home, out)
    return out


def check_file(path, home=None):
    out = []
    try:
        with open(path) as fh: text = fh.read()
    except FileNotFoundError: add(out, path, "error", "", "file not found"); return out
    except OSError as e: add(out, path, "error", "", f"cannot read: {e.strerror}"); return out
    try: doc = json.loads(text)
    except ValueError as e: add(out, path, "error", "", f"not valid JSON: {e}"); return out
    return check_doc(doc, path, home)


def default_files(cwd=None, home=None):
    cwd = cwd or os.getcwd(); home = home or os.path.expanduser("~")
    cands = [os.path.join(home, ".claude", "settings.json"), os.path.join(cwd, ".claude", "settings.json"),
             os.path.join(cwd, ".claude", "settings.local.json"), os.path.join(cwd, "hooks", "hooks.json")]
    return [p for p in cands if os.path.isfile(p)]


def run(argv, cwd=None, home=None):
    """-> (exit code, output)."""
    flags = [a for a in argv if a.startswith("--")]
    if any(f != "--json" for f in flags): return 2, "usage: hooks_check.py [FILE ...] [--json]"
    files = [a for a in argv if not a.startswith("--")]
    named = bool(files)
    files = files or default_files(cwd, home)
    res = [f for p in files for f in check_file(p, home)]
    code = 1 if any(f["level"] == "error" for f in res) else 0
    if "--json" in flags: return code, json.dumps(res, indent=1, sort_keys=True)
    if not files and not named: return 0, "no settings files found (looked for ~/.claude/settings.json, ./.claude/settings.json, ./.claude/settings.local.json, ./hooks/hooks.json)"
    lines = [f"{f['level'].upper():5} {f['file']}" + (f" {f['where']}" if f["where"] else "") + f": {f['msg']}" for f in res]
    bad = {f["file"] for f in res}
    lines += [f"ok    {p}" for p in files if p not in bad]
    return code, "\n".join(lines)


if __name__ == "__main__":
    c, o = run(sys.argv[1:]); print(o); sys.exit(c)
