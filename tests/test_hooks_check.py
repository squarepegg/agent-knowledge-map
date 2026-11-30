"""Spec for scripts/hooks_check.py: a malformed hooks block does not error in Claude Code, the hook just never fires.
Each check is flipped alone on a hand-written fixture; exit codes, defaults and determinism are pinned."""
import json, os, sys, tempfile, unittest
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hooks_check as hc  # noqa: E402


def doc(event="Stop", **hook):
    h = {"type": "command", "command": "echo hi"}
    h.update(hook)
    return {"hooks": {event: [{"hooks": [h]}]}}


def findings(d, **kw):
    return hc.check_doc(d, "f", **kw)


def msgs(d, level=None, **kw):
    return [f["msg"] for f in findings(d, **kw) if level in (None, f["level"])]


class Valid(unittest.TestCase):
    def test_a_well_formed_block_has_no_findings(self):
        self.assertEqual(findings(doc()), [])

    def test_matcher_star_and_empty_match_everything_and_are_valid(self):
        for m in ("*", "", "Edit|Write|MultiEdit", "Bash"):
            d = doc("PostToolUse"); d["hooks"]["PostToolUse"][0]["matcher"] = m
            self.assertEqual(findings(d), [], m)

    def test_a_file_without_hooks_is_fine(self):
        self.assertEqual(findings({"permissions": {}}), [])

    def test_timeout_may_be_an_integer_or_float(self):
        self.assertEqual(findings(doc(timeout=600)), [])
        self.assertEqual(findings(doc(timeout=1.5)), [])


class Shape(unittest.TestCase):
    def test_top_level_must_be_an_object(self):
        self.assertTrue(any("object" in m for m in msgs([1], "error")))

    def test_hooks_must_be_an_object(self):
        self.assertTrue(any("`hooks` must be an object" in m for m in msgs({"hooks": []}, "error")))

    def test_event_value_must_be_a_list(self):
        self.assertTrue(any("must be a list" in m for m in msgs({"hooks": {"Stop": {}}}, "error")))

    def test_entry_must_be_an_object_with_a_hooks_list(self):
        self.assertTrue(any("needs a `hooks` list" in m for m in msgs({"hooks": {"Stop": [{"matcher": "x"}]}}, "error")))
        self.assertTrue(any("needs a `hooks` list" in m for m in msgs({"hooks": {"Stop": ["x"]}}, "error")))

    def test_hook_must_be_an_object(self):
        self.assertTrue(any("must be an object" in m for m in msgs({"hooks": {"Stop": [{"hooks": ["x"]}]}}, "error")))

    def test_a_finding_says_where_it_is(self):
        f = findings({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "ok"}, {"type": "command", "command": " "}]}]}})
        self.assertEqual([x["where"] for x in f], ["Stop[0].hooks[1]"])


class Events(unittest.TestCase):
    def test_wrong_case_is_an_error_with_the_right_name(self):
        m = msgs(doc("stop"), "error")
        self.assertEqual(len(m), 1)
        self.assertIn("Stop", m[0])

    def test_wrong_case_is_found_whatever_the_casing(self):
        for e in ("STOP", "sTOP", "pretooluse", "Posttooluse"):
            self.assertEqual(len(msgs(doc(e), "error")), 1, e)

    def test_unknown_event_is_only_a_warning(self):
        d = doc("OnFinish")
        self.assertEqual(msgs(d, "error"), [])
        self.assertTrue(any("unknown event" in m for m in msgs(d, "warn")))

    def test_every_known_event_is_accepted(self):
        for e in ("PreToolUse", "PostToolUse", "UserPromptSubmit", "Notification", "Stop", "SubagentStop", "PreCompact", "SessionStart", "SessionEnd"):
            self.assertEqual(findings(doc(e)), [], e)

    def test_prompt_and_agent_hooks_are_valid_types(self):
        for t in ("prompt", "agent"):
            self.assertEqual(findings(doc(type=t, prompt="check it")), [], t)


class HookFields(unittest.TestCase):
    def test_type_is_required(self):
        h = {"command": "echo hi"}
        self.assertTrue(any("type" in m for m in msgs({"hooks": {"Stop": [{"hooks": [h]}]}}, "error")))

    def test_command_hook_needs_a_command(self):
        for bad in ("", "  ", None, 3):
            self.assertTrue(any("`command`" in m for m in msgs(doc(command=bad), "error")), repr(bad))

    def test_unknown_type_is_only_a_warning(self):
        d = doc(type="webhook")
        self.assertEqual(msgs(d, "error"), [])
        self.assertTrue(any("webhook" in m for m in msgs(d, "warn")))

    def test_timeout_must_be_a_positive_number(self):
        for bad in (0, -5, "60", True, None):
            self.assertTrue(any("timeout" in m for m in msgs(doc(timeout=bad), "error")), repr(bad))

    def test_matcher_must_be_a_valid_regex(self):
        d = doc("PostToolUse"); d["hooks"]["PostToolUse"][0]["matcher"] = "Edit|(Write"
        self.assertTrue(any("matcher" in m for m in msgs(d, "error")))

    def test_matcher_must_be_a_string(self):
        d = doc("PostToolUse"); d["hooks"]["PostToolUse"][0]["matcher"] = ["Edit"]
        self.assertTrue(any("matcher" in m for m in msgs(d, "error")))


class Scripts(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.s = os.path.join(self.d, "gate.py")
        Path(self.s).write_text("print(1)")

    def test_an_existing_absolute_script_passes(self):
        self.assertEqual(findings(doc(command=f"python3 {self.s} stop")), [])

    def test_a_missing_absolute_script_is_an_error(self):
        m = msgs(doc(command=f"python3 {self.s}.gone stop"), "error")
        self.assertEqual(len(m), 1)
        self.assertIn("not found", m[0])

    def test_env_assignments_before_the_command_are_skipped(self):
        self.assertEqual(findings(doc(command=f"A=/nope/x B=1 python3 {self.s}")), [])
        self.assertTrue(msgs(doc(command="A=/nope/x python3 /nope/y.py"), "error"))
        self.assertTrue(msgs(doc(command="A=1 B=2 C=3 python3 /nope/y.py"), "error"), "a path after three assignments is still the first thing run")

    def test_an_interpreter_option_with_an_argument_is_skipped(self):
        self.assertEqual(findings(doc(command=f"python3 -W ignore {self.s}")), [])
        self.assertTrue(msgs(doc(command="python3 -W ignore /nope/y.py"), "error"))

    def test_a_path_with_a_variable_is_not_checked(self):
        self.assertEqual(findings(doc(command='python3 "${CLAUDE_PLUGIN_ROOT}/scripts/x.py"')), [])
        self.assertEqual(findings(doc(command="python3 $HOME/x.py")), [])
        self.assertEqual(findings(doc(command="python3 /nope/$X/y.py")), [])
        self.assertEqual(findings(doc(command="python3 /nope/${X}.py")), [])

    def test_a_relative_path_is_not_checked(self):
        self.assertEqual(findings(doc(command="python3 scripts/nope.py")), [])

    def test_tilde_is_expanded_against_home(self):
        self.assertTrue(msgs(doc(command="python3 ~/definitely-not-here-xyz/y.py"), "error"))
        Path(self.d, "x.py").write_text("1")
        self.assertEqual(findings(doc(command="python3 ~/x.py"), home=self.d), [])

    def test_inline_code_is_not_a_script(self):
        self.assertEqual(findings(doc(command='python3 -c "print(1)"')), [])
        self.assertEqual(findings(doc(command="python3 -c pass /nope/arg")), [])

    def test_an_unparseable_command_is_left_to_the_shell(self):
        self.assertEqual(findings(doc(command="echo 'unterminated")), [])

    def test_only_the_first_four_words_are_searched(self):
        self.assertEqual(findings(doc(command="echo a b c /nope/y.py")), [])

    def test_a_non_command_hook_is_not_path_checked(self):
        self.assertEqual(msgs(doc(type="prompt", command="/nope/x.py", prompt="check it"), "error"), [])


class Files(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def write(self, name, text):
        p = os.path.join(self.d, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        Path(p).write_text(text)
        return p

    def test_invalid_json_is_an_error(self):
        p = self.write("s.json", "{nope")
        f = hc.check_file(p)
        self.assertEqual([x["level"] for x in f], ["error"])
        self.assertIn("JSON", f[0]["msg"])

    def test_a_missing_file_is_an_error_when_named(self):
        f = hc.check_file(os.path.join(self.d, "absent.json"))
        self.assertEqual([x["level"] for x in f], ["error"])
        self.assertIn("not found", f[0]["msg"])

    def test_default_files_are_only_those_that_exist(self):
        self.write(".claude/settings.json", json.dumps(doc()))
        self.write("hooks/hooks.json", json.dumps(doc()))
        got = hc.default_files(cwd=self.d, home=os.path.join(self.d, "nohome"))
        self.assertEqual(got, [os.path.join(self.d, ".claude", "settings.json"), os.path.join(self.d, "hooks", "hooks.json")])

    def test_default_files_include_home_settings_first(self):
        self.write("home/.claude/settings.json", "{}")
        self.write("proj/.claude/settings.json", "{}")
        self.write("proj/.claude/settings.local.json", "{}")
        got = hc.default_files(cwd=os.path.join(self.d, "proj"), home=os.path.join(self.d, "home"))
        self.assertEqual(got, [os.path.join(self.d, "home", ".claude", "settings.json"), os.path.join(self.d, "proj", ".claude", "settings.json"), os.path.join(self.d, "proj", ".claude", "settings.local.json")])


class Cli(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.good = os.path.join(self.d, "good.json"); Path(self.good).write_text(json.dumps(doc()))
        self.bad = os.path.join(self.d, "bad.json"); Path(self.bad).write_text(json.dumps(doc("stop")))
        self.warn = os.path.join(self.d, "warn.json"); Path(self.warn).write_text(json.dumps(doc("OnFinish")))

    def test_clean_files_exit_zero(self):
        code, out = hc.run([self.good])
        self.assertEqual(code, 0)
        self.assertIn("ok", out)

    def test_an_error_exits_one_and_names_the_file(self):
        code, out = hc.run([self.good, self.bad])
        self.assertEqual(code, 1)
        self.assertIn(self.bad, out)
        self.assertIn("ERROR", out)
        self.assertNotIn(f"ok    {self.bad}", out)
        self.assertIn(f"ok    {self.good}", out)

    def test_warnings_alone_exit_zero_but_are_shown(self):
        code, out = hc.run([self.warn])
        self.assertEqual(code, 0)
        self.assertIn("WARN", out)

    def test_no_files_and_none_found_is_a_clean_run(self):
        code, out = hc.run([], cwd=self.d, home=os.path.join(self.d, "nohome"))
        self.assertEqual(code, 0)
        self.assertIn("no settings files", out)

    def test_json_output_is_sorted_data(self):
        code, out = hc.run([self.bad, "--json"])
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(data[0]), ["file", "level", "msg", "where"])
        self.assertEqual(list(data[0]), ["file", "level", "msg", "where"], "keys are written sorted")

    def test_output_is_deterministic(self):
        self.assertEqual(hc.run([self.bad, self.warn, self.good]), hc.run([self.bad, self.warn, self.good]))

    def test_an_unknown_flag_is_a_usage_error(self):
        code, out = hc.run(["--nope"])
        self.assertEqual(code, 2)
        self.assertIn("usage", out)

    def test_the_shipped_plugin_hooks_file_is_valid(self):
        code, out = hc.run([os.path.join(ROOT, "hooks", "hooks.json")])
        self.assertEqual((code, "ERROR" in out), (0, False), out)

    def test_the_done_gate_style_settings_pass(self):
        s = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python3 " + os.path.abspath(__file__) + " stop", "timeout": 600}]}],
                       "PostToolUse": [{"matcher": "Edit|Write|MultiEdit", "hooks": [{"type": "command", "command": "python3 " + os.path.abspath(__file__) + " edit", "timeout": 90}]}]}}
        self.assertEqual(findings(s), [])


if __name__ == "__main__": unittest.main()
