"""ratchet: eval/recall pass counts may rise, never fall; the baseline is raise-only unless forced."""
import json, os, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import ratchet

QUESTIONS = """- {id: q1, q: "how are customer emails stored", run: {search: "customer emails"}, expect: ["hashed"]}
- {id: broken, q: "a must that fails", run: {search: "customer emails"}, expect: ["pepper"]}
- {id: gap, q: "known gap", run: {search: "customer emails"}, expect: ["pepper"], tier: coverage}
"""
RECALL = """- {q: "can I get the customer emails in the warehouse?", expect: "facts/mail"}
- {q: "can I get the customer emails in the warehouse?", expect: "facts/other"}
- {q: "can I get the customer emails in the warehouse?", expect: "facts/nope"}
"""


class Pure(unittest.TestCase):
    def test_regressions_lists_every_metric_below_baseline(self):
        self.assertEqual(ratchet.regressions({"a": 3, "b": 1}, {"a": 3, "b": 2, "c": 1}), [("b", 2, 1), ("c", 1, 0)])   # equal passes; a metric that vanished counts as 0
        self.assertEqual(ratchet.regressions({"a": 5}, {"a": 3}), [])

    def test_merged_takes_the_larger_and_keeps_unmeasured_metrics(self):
        self.assertEqual(ratchet.merged({"a": 5, "b": 1}, {"a": 3, "b": 2, "c": 4}), {"a": 5, "b": 2, "c": 4})


    def test_recall_hits_counts_rank_one_and_top_five(self):
        self.assertEqual(ratchet.recall_hits([1, 2, 5, 6, None, 1]), (2, 4)); self.assertEqual(ratchet.recall_hits([]), (0, 0))


class Cli(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d)
        os.makedirs(f"{self.d}/facts"); os.makedirs(f"{self.d}/evals")
        open(f"{self.d}/facts/mail.md", "w").write("title: Customer emails are hashed\nstored as salted hashes\n")
        open(f"{self.d}/facts/other.md", "w").write("title: Billing notes\nthe customer asked about emails sent\n")      # ranks 2nd for the recall query
        self.write_q(QUESTIONS); open(f"{self.d}/evals/recall.yaml", "w").write(RECALL)

    def write_q(self, text): open(f"{self.d}/evals/questions.yaml", "w").write(text)
    def base(self): return json.load(open(f"{self.d}/evals/baseline.json"))["metrics"]

    def ratchet(self, *args):
        p = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "ratchet.py"), *args], env={**os.environ, "BRAIN_DIR": self.d}, capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def test_no_baseline_means_nothing_to_ratchet(self):
        self.assertEqual(self.ratchet("--check")[0], 0)

    def test_update_writes_counts_and_check_passes_at_equal(self):
        self.assertEqual(self.ratchet("--update")[0], 0)
        self.assertEqual(self.base(), {"eval_must_passed": 1, "eval_coverage_passed": 0, "recall_at1_hits": 1, "recall_at5_hits": 2})   # 2 musts (1 passes); recall: hit@1, hit@2, miss
        self.assertEqual(self.ratchet("--check")[0], 0)

    def test_deleting_a_passing_question_is_a_regression_and_update_refuses_it(self):
        self.ratchet("--update"); self.write_q("".join(QUESTIONS.splitlines(True)[1:]))          # q1 (must, passing) is gone
        rc, out = self.ratchet("--check"); self.assertEqual(rc, 1); self.assertIn("REGRESSION eval_must_passed: baseline 1, measured 0", out)
        before = open(f"{self.d}/evals/baseline.json").read()
        rc, out = self.ratchet("--update"); self.assertEqual(rc, 1); self.assertIn("refusing", out); self.assertEqual(open(f"{self.d}/evals/baseline.json").read(), before)
        self.assertEqual(self.ratchet("--update", "--force")[0], 0); self.assertEqual(self.base()["eval_must_passed"], 0)   # a human can still reset

    def test_a_better_score_passes_and_raises_the_baseline(self):
        self.ratchet("--update"); self.write_q(QUESTIONS.replace('["pepper"], tier', '["hashed"], tier'))   # the coverage gap is now answered
        self.assertEqual(self.ratchet("--check")[0], 0)
        self.assertEqual(self.ratchet("--update")[0], 0); self.assertEqual(self.base()["eval_coverage_passed"], 1)

    def test_check_compares_against_the_given_baseline_file(self):
        self.ratchet("--update"); other = f"{self.d}/main.json"
        json.dump({"metrics": {"recall_at5_hits": 9}}, open(other, "w"))
        rc, out = self.ratchet("--check", "--baseline", other); self.assertEqual(rc, 1); self.assertIn("recall_at5_hits: baseline 9, measured 2", out)
        self.assertEqual(self.ratchet("--check", "--baseline", f"{self.d}/absent.json")[0], 0)


if __name__ == "__main__": unittest.main()
