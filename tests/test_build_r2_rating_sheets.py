"""Rating workbooks of the R2 replication (build_r2_rating_sheets.py). Synthetic items and synthetic answers only: the pipeline is tested, no real post
is read, no real workbook is built and no answer is ever suggested."""
import csv, hashlib, io, json, os, shutil, subprocess, sys, tempfile, unittest, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
from openpyxl import load_workbook
import build_r2_rating_sheets as S
import analyze_r2_replication as A

N_A, N_B, N_BR = 14, 10, 6                       # 30 synthetic rows
ID = lambda k: f"{k:012x}"                       # item ids look like the real ones (12 hex)
POSTS = {}


def make_inputs(d):
    """Synthetic items (part A), HateXplain-style R2 items (B and bridge), frame and practice file."""
    items, partb, frame = [], [], []
    for k in range(N_A):
        pid = f"davidson2017_{900 + k}"; txt = f"synthetic text number {k} alpha"
        if k == 0: txt = "=SUM(1,2) starts like a formula"
        if k == 1: txt = "+44 plus sign and \x07 a control character"
        items += [{"item_id": ID(k) + "o", "post_id": pid, "mr": "ORIG", "text": txt}, {"item_id": ID(k), "post_id": pid, "mr": "R2", "text": txt}]
        frame.append({"item_id": ID(k), "part": "A", "stratum": ["offensive_ambiguous", "offensive_non_ambiguous", "hatespeech", "normal"][k % 4]})
    for k in range(N_B + N_BR):
        pid = f"hx_{k}_gab"; partb.append({"item_id": ID(100 + k), "post_id": pid, "mr": "R2", "text": f"synthetic board text {k} beta"})
        frame.append({"item_id": ID(100 + k), "part": "B" if k < N_B else "bridge", "stratum": "offensive_non_ambiguous"})
    pr = [{"post_id": f"davidson2017_{5000 + k}", "stratum": "normal", "policy_text": "x", "text": f"practice synthetic {k}"} for k in range(10)]
    paths = {n: os.path.join(d, n) for n in ("items.jsonl", "frame.jsonl", "partb.jsonl", "practice.jsonl")}
    for n, rows in (("items.jsonl", items), ("frame.jsonl", frame), ("partb.jsonl", partb), ("practice.jsonl", pr)):
        open(paths[n], "w", encoding="utf-8").write("".join(json.dumps(r) + "\n" for r in rows))
    return paths, items, partb, frame


def build(d, **kw):
    paths, items, partb, frame = make_inputs(d); m, p = os.path.join(d, "materials"), os.path.join(d, "private")
    n = S.build(m, p, paths["items.jsonl"], paths["frame.jsonl"], paths["practice.jsonl"], paths["partb.jsonl"], gates=False, **kw)
    return m, p, n, frame


def fill(path, fn, sheet="Penilaian", consent=True, prior="Tidak"):
    """Synthetic answers: fn(text) -> answer."""
    wb = load_workbook(path); ws = wb[sheet]
    ac = next(c for c in range(1, ws.max_column + 1) if ws.cell(S.HDR, c).value == "Jawaban")
    for r in range(S.FIRST, ws.max_row + 1):
        if ws.cell(r, 2).value is not None: ws.cell(r, ac).value = fn(ws.cell(r, 2).value)
    role = "adjudicator" if sheet == "Keputusan" else "rater"; r1, r2 = S.consent_rows(role)
    wb["Petunjuk"].cell(r1, 3).value = S.CONSENT_YES if consent else None; wb["Petunjuk"].cell(r2, 3).value = prior; wb.save(path)


def h(t, salt=""): return int(hashlib.sha1((salt + t).encode()).hexdigest(), 16)
def ans1(t): return [S.YES, S.NO, S.NO, S.UNSURE][h(t, "1") % 4]
def ans2(t): return [S.YES, S.NO, S.YES, S.UNSURE][h(t, "2") % 4]


class Workbooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(); cls.m, cls.p, cls.n, cls.frame = build(cls.d); os.makedirs(cls.d + "_x"); cls.paths, cls.items, cls.partb, _ = make_inputs(cls.d + "_x")

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.d, True); shutil.rmtree(cls.d + "_x", True)

    def wb(self, r): return load_workbook(os.path.join(self.m, f"rater{r}.xlsx"))

    def test_rows_and_sheets(self):
        self.assertEqual(self.n, N_A + N_B + N_BR)
        for r in (1, 2):
            wb = self.wb(r); self.assertEqual(wb.sheetnames, ["Petunjuk", "Latihan", "Penilaian"])
            self.assertEqual([wb[n].sheet_state for n in wb.sheetnames], ["visible"] * 3)
            ws = wb["Penilaian"]; self.assertEqual(ws.max_row - S.FIRST + 1, self.n); self.assertEqual(wb["Latihan"].max_row - S.FIRST + 1, 10)

    def test_visible_columns_are_number_text_answer_only(self):
        ws = self.wb(1)["Penilaian"]; heads = [ws.cell(S.HDR, c).value for c in range(1, ws.max_column + 1)]
        self.assertEqual(heads, ["No", "Teks", "Jawaban", "token"])
        hidden = [k for k, dim in ws.column_dimensions.items() if dim.hidden]; self.assertEqual(hidden, ["D"])
        self.assertEqual([ws.cell(S.FIRST + i, 1).value for i in range(self.n)], list(range(1, self.n + 1)))

    def test_every_post_once_per_rater_in_different_orders(self):
        texts = {r: [self.wb(r)["Penilaian"].cell(S.FIRST + i, 2).value for i in range(self.n)] for r in (1, 2)}
        self.assertEqual(sorted(texts[1]), sorted(texts[2])); self.assertEqual(len(set(texts[1])), self.n); self.assertNotEqual(texts[1], texts[2])
        want = {S._text(i["text"]) for i in self.items if i["mr"] == "R2"} | {S._text(i["text"]) for i in self.partb}
        self.assertEqual(set(texts[1]), want)

    def test_no_label_stratum_part_id_or_model_output_anywhere_in_the_files(self):
        secrets_ = ({i["item_id"] for i in self.items} | {i["post_id"] for i in self.items} | {i["item_id"] for i in self.partb} | {i["post_id"] for i in self.partb}
                    | {"offensive_ambiguous", "offensive_non_ambiguous", "hatespeech", "bridge", "davidson", "Davidson", "hatexplain", "HateXplain", "violating", "gold", "stratum", "item_id", "post_id"})
        for r in (1, 2):
            z = zipfile.ZipFile(os.path.join(self.m, f"rater{r}.xlsx")); blob = "".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist())
            for s in secrets_: self.assertNotIn(s, blob, s)
            names = z.namelist(); self.assertFalse([n for n in names if "comment" in n.lower() or "vml" in n.lower()]); self.assertNotRegex(blob, r"<definedName[ >]")      # an empty <definedNames /> element is fine; no name is defined
            self.assertNotIn('state="hidden"', blob); self.assertNotIn("veryHidden", blob)
            core = z.read("docProps/core.xml").decode(); self.assertIn("openpyxl", core); self.assertNotIn(("hil" + "man"), core.lower())

    def test_token_is_opaque_and_matches_the_key_only(self):
        tok = [self.wb(1)["Penilaian"].cell(S.FIRST + i, 4).value for i in range(self.n)]; self.assertEqual(len(set(tok)), self.n)
        key = list(csv.DictReader(open(os.path.join(self.p, "key.csv")))); self.assertEqual({k["token"] for k in key}, set(tok))
        ids = {i["item_id"] for i in self.items} | {i["item_id"] for i in self.partb}
        for t in tok: self.assertNotIn(t, ids); self.assertEqual(len(t), 10)
        self.assertEqual(sorted(int(k["position_rater1"]) for k in key), list(range(1, self.n + 1)))
        for k in key:
            for r in (1, 2): self.assertEqual(self.wb(r)["Penilaian"].cell(S.FIRST + int(k[f"position_rater{r}"]) - 1, 4).value, k["token"])

    def test_answer_cells_are_dropdowns_and_everything_else_is_locked(self):
        wb = self.wb(1); ws = wb["Penilaian"]
        self.assertTrue(ws.protection.sheet); dv = ws.data_validations.dataValidation; self.assertEqual(len(dv), 1)
        self.assertEqual(dv[0].formula1, '"Melanggar,Tidak melanggar,Tidak bisa menilai"'); self.assertEqual(dv[0].type, "list")
        self.assertEqual(len(str(dv[0].sqref).split()), self.n)
        for i in range(self.n):
            r = S.FIRST + i; self.assertTrue(ws.cell(r, 2).protection.locked); self.assertFalse(ws.cell(r, 3).protection.locked); self.assertIsNone(ws.cell(r, 3).value)

    def test_texts_that_look_like_formulas_stay_text_and_control_characters_go(self):
        ws = self.wb(1)["Penilaian"]; cells = [ws.cell(S.FIRST + i, 2) for i in range(self.n)]
        f = [c for c in cells if str(c.value).startswith("=SUM")]; self.assertEqual(len(f), 1); self.assertEqual(f[0].data_type, "s")
        g = [c for c in cells if str(c.value).startswith("+44")]; self.assertEqual(g[0].value, "+44 plus sign and  a control character")

    def test_instruction_sheet_content(self):
        ws = self.wb(1)["Petunjuk"]; txt = "\n".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
        for must in (S.NARROW_ID, S.NARROW_EN, S.QUESTION, S.YES, S.NO, S.UNSURE, "PERINGATAN ISI", "Tujuan riset", "melewati baris", "berhenti", "beristirahat", "AI", "berdiskusi",
                     "Persetujuan ikut serta", "pernah ikut menilai"):
            self.assertIn(must, txt, must)
        r1, r2 = S.consent_rows("rater"); self.assertEqual(ws.cell(r1, 3).value, None); self.assertEqual(ws.cell(r2, 3).value, None)
        self.assertEqual(len(ws.data_validations.dataValidation), 2); self.assertFalse(ws.cell(r1, 3).protection.locked)
        self.assertIn(f"{self.n} baris", ws.cell(4, 2).value); self.assertIn("Penilaian manusia", ws.cell(3, 2).value)

    def test_practice_sheet_is_separate(self):
        wb = self.wb(1); pr = [wb["Latihan"].cell(S.FIRST + i, 2).value for i in range(10)]
        self.assertEqual(pr, [f"practice synthetic {k}" for k in range(10)])
        main = {wb["Penilaian"].cell(S.FIRST + i, 2).value for i in range(self.n)}; self.assertFalse(set(pr) & main)
        self.assertEqual([wb["Latihan"].cell(S.HDR, c).value for c in range(1, 4)], ["No", "Teks", "Jawaban"])

    def test_rebuild_is_refused_without_force_and_keeps_the_answers(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); m, p, n, _ = build(d); fill(os.path.join(m, "rater1.xlsx"), ans1)
        with self.assertRaises(SystemExit): build(d)
        self.assertIsNotNone(load_workbook(os.path.join(m, "rater1.xlsx"))["Penilaian"].cell(S.FIRST, 3).value)

    def test_private_files_and_ignore_rules(self):
        self.assertTrue(os.path.exists(os.path.join(self.p, "secret.txt"))); self.assertEqual(len(open(os.path.join(self.p, "secret.txt")).read().strip()), 32)
        if subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], capture_output=True).returncode != 0: self.skipTest("no git repository (reviewer archive)")
        for f in ("results/r2_replication/private/key.csv", "results/r2_replication/private/secret.txt", "results/r2_replication/materials/rater1.xlsx", "results/r2_replication/materials/adjudicator.xlsx"):
            self.assertEqual(subprocess.run(["git", "check-ignore", "-q", f]).returncode, 0, f)
        self.assertNotEqual(subprocess.run(["git", "check-ignore", "-q", "build_r2_rating_sheets.py"]).returncode, 0)


class Adjudication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(); cls.m, cls.p, cls.n, cls.frame = build(cls.d)
        cls.r1, cls.r2 = (os.path.join(cls.m, f"rater{i}.xlsx") for i in (1, 2)); fill(cls.r1, ans1); fill(cls.r2, ans2, prior="Ya")
        cls.adj = os.path.join(cls.m, "adjudicator.xlsx"); cls.info = S.adjudicate(cls.r1, cls.r2, cls.adj, os.path.join(cls.p, "secret.txt"))
        w1, w2 = S.read_sheet(cls.r1)[0], S.read_sheet(cls.r2)[0]
        cls.need = {t for t in w1 if S.needs_decision(w1[t][1], w2[t][1])}; cls.w1, cls.w2 = w1, w2

    @classmethod
    def tearDownClass(cls): shutil.rmtree(cls.d, True)

    def test_only_rows_that_need_a_decision(self):
        rows = S.read_sheet(self.adj, "Keputusan")[0]; self.assertEqual(set(rows), self.need); self.assertEqual(self.info["rows_for_adjudication"], len(self.need))
        self.assertTrue(0 < len(self.need) < self.n)
        agree = [t for t in self.w1 if t not in self.need]; self.assertTrue(agree)
        for t in agree: self.assertIn(self.w1[t][1], (S.YES, S.NO)); self.assertEqual(self.w1[t][1], self.w2[t][1])

    def test_both_answers_shown_without_rater_names_in_random_order(self):
        ws = load_workbook(self.adj)["Keputusan"]; heads = [ws.cell(S.HDR, c).value for c in range(1, ws.max_column + 1)]
        self.assertEqual(heads, ["No", "Teks", "Jawaban 1", "Jawaban 2", "Jawaban", "token"])
        tok = {ws.cell(r, 6).value: r for r in range(S.FIRST, ws.max_row + 1)}; first_is_rater1 = []
        for t, r in tok.items():
            shown = (ws.cell(r, 3).value, ws.cell(r, 4).value); self.assertEqual(sorted(shown), sorted([self.w1[t][1], self.w2[t][1]])); first_is_rater1.append(shown[0] == self.w1[t][1] and shown != (self.w2[t][1], self.w1[t][1]))
        self.assertTrue(any(first_is_rater1) and not all(first_is_rater1))                              # both orders occur
        blob = "".join(zipfile.ZipFile(self.adj).read(n).decode("utf-8", "ignore") for n in zipfile.ZipFile(self.adj).namelist()).lower()
        for bad in ("rater1", "rater 1", "rater2", "penilai 1", "penilai 2", "item_id", "post_id", "davidson", "hatexplain"): self.assertNotIn(bad, blob)

    def test_order_differs_from_both_rater_orders_and_is_reproducible(self):
        ws = load_workbook(self.adj)["Keputusan"]; t1 = [ws.cell(r, 2).value for r in range(S.FIRST, ws.max_row + 1)]
        self.assertEqual(sorted(t1), sorted({self.w1[t][0] for t in self.need}))
        adj2 = os.path.join(self.m, "adjudicator2.xlsx"); S.adjudicate(self.r1, self.r2, adj2, os.path.join(self.p, "secret.txt"))
        ws2 = load_workbook(adj2)["Keputusan"]; self.assertEqual(t1, [ws2.cell(r, 2).value for r in range(S.FIRST, ws2.max_row + 1)])

    def test_adjudicate_never_opens_the_key(self):
        import inspect
        src = inspect.getsource(S.adjudicate); self.assertNotIn("key.csv", src); self.assertNotIn("csv", src); self.assertEqual(src.count("open("), 1)       # only the secret seed is opened

    def test_adjudicator_sheet_is_a_dropdown_and_locked(self):
        ws = load_workbook(self.adj)["Keputusan"]; self.assertTrue(ws.protection.sheet)
        for r in range(S.FIRST, ws.max_row + 1): self.assertTrue(ws.cell(r, 3).protection.locked); self.assertFalse(ws.cell(r, 5).protection.locked); self.assertIsNone(ws.cell(r, 5).value)

    def test_refuses_incomplete_or_different_rater_workbooks(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); m, p, n, _ = build(d)
        r1, r2 = (os.path.join(m, f"rater{i}.xlsx") for i in (1, 2)); fill(r1, ans1)
        with self.assertRaises(SystemExit) as c: S.adjudicate(r1, r2, os.path.join(m, "a.xlsx"), os.path.join(p, "secret.txt"))
        self.assertIn("not answered", str(c.exception))


class Export(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True); self.m, self.p, self.n, self.frame = build(self.d)
        self.r1, self.r2 = (os.path.join(self.m, f"rater{i}.xlsx") for i in (1, 2)); fill(self.r1, ans1); fill(self.r2, ans2, prior="Ya")
        self.adj = os.path.join(self.m, "adjudicator.xlsx"); S.adjudicate(self.r1, self.r2, self.adj, os.path.join(self.p, "secret.txt"))
        self.key = os.path.join(self.p, "key.csv"); self.out = os.path.join(self.d, "ratings.csv")

    def adjudicate_all(self, fn=lambda t: S.NO, **kw): fill(self.adj, fn, "Keputusan", **kw)

    def test_csv_is_read_by_the_analyzer_and_finalised_as_in_the_protocol(self):
        self.adjudicate_all(lambda t: [S.YES, S.NO, S.UNSURE][h(t, "3") % 3])
        info = S.export(self.r1, self.r2, self.adj, self.out, self.key); self.assertEqual(info["rows"], self.n)
        rows = list(csv.DictReader(open(self.out))); self.assertEqual(list(rows[0]), ["post_id", "rater1", "rater2", "adjudicator"])
        self.assertEqual(len(rows), self.n); self.assertEqual([r["post_id"] for r in rows], sorted(r["post_id"] for r in rows))
        rat = A.read_ratings(self.out); self.assertEqual(len(rat), self.n)
        pid = {k["token"]: k["post_id"] for k in csv.DictReader(open(self.key))}; w1, w2 = S.read_sheet(self.r1)[0], S.read_sheet(self.r2)[0]
        for t, p in pid.items():
            a1, a2 = w1[t][1], w2[t][1]; r = [x for x in rows if x["post_id"] == p][0]
            self.assertEqual((r["rater1"], r["rater2"]), (a1, a2)); self.assertEqual(bool(r["adjudicator"]), S.needs_decision(a1, a2))
            fin = A.finalise(rat[p])
            if not S.needs_decision(a1, a2): self.assertEqual(fin, "violates" if a1 == S.YES else "allowed")
            else: self.assertEqual(fin, {S.YES: "violates", S.NO: "allowed", S.UNSURE: "undecidable"}[r["adjudicator"]])
        self.assertEqual(info["rows_adjudicated"] + info["agreement_rows"], self.n)

    def test_part_b_and_bridge_use_hatexplain_post_ids_and_part_a_davidson_ones(self):
        self.adjudicate_all(); S.export(self.r1, self.r2, self.adj, self.out, self.key)
        ids = [r["post_id"] for r in csv.DictReader(open(self.out))]
        self.assertEqual(sum(i.startswith("davidson2017_") for i in ids), N_A); self.assertEqual(sum(i.startswith("hx_") for i in ids), N_B + N_BR)

    def test_no_rater_identity_in_the_outputs(self):
        self.adjudicate_all(); S.export(self.r1, self.r2, self.adj, self.out, self.key)
        side = json.load(open(os.path.splitext(self.out)[0] + "_participation.json")); self.assertEqual(side["prior_participation"], {"rater1": "Tidak", "rater2": "Ya", "adjudicator": "Tidak"})
        blob = open(self.out).read() + json.dumps(side)
        for bad in ("@", ("hil" + "man"), "token", "Penilai"): self.assertNotIn(bad, blob)

    def test_refuses_unanswered_rows_missing_consent_and_wrong_adjudicator_rows(self):
        def refused(word):
            with self.assertRaises(SystemExit) as c: S.export(self.r1, self.r2, self.adj, self.out, self.key)
            self.assertIn(word, str(c.exception)); self.assertFalse(os.path.exists(self.out))
        refused("consent")                                                                                        # adjudicator sheet untouched
        self.adjudicate_all(consent=False); refused("consent")
        fill(self.adj, lambda t: None, "Keputusan"); refused("not answered")                                      # consent ticked, decisions missing
        self.adjudicate_all(); fill(self.r2, lambda t: None); refused("not answered")                             # a rater sheet wiped
        fill(self.r2, ans2, consent=False); refused("consent")

    def test_refuses_an_adjudicator_sheet_with_the_wrong_rows(self):
        fill(self.r2, ans1)                                                                                       # raters now agree on every row: nothing to decide
        self.adjudicate_all()
        with self.assertRaises(SystemExit) as c: S.export(self.r1, self.r2, self.adj, self.out, self.key)
        self.assertIn("exactly", str(c.exception))

    def test_the_practice_sheet_is_never_exported(self):
        fill(self.r1, lambda t: S.YES, "Latihan"); self.adjudicate_all(); S.export(self.r1, self.r2, self.adj, self.out, self.key)
        self.assertNotIn("practice", open(self.out).read())


class Gates(unittest.TestCase):
    def test_pins_are_the_protocol_hashes(self):
        proto = open(S.PROTOCOL).read()
        for h_ in S.PINS.values(): self.assertIn(h_, proto)
        for f, h_ in S.PINS.items(): self.assertEqual(S.sha1(f), h_)
        self.assertEqual(S.EXPECTED_ROWS, len(S._load(S.FRAME)))

    def test_gate_refuses_a_draft_a_changed_file_and_a_wrong_row_count(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); pr = os.path.join(d, "P.md"); open(pr, "w").write("Status: **DRAFT 2**\n")
        with self.assertRaises(SystemExit) as c: S.check_gates(protocol=pr, pins={})
        self.assertIn("FROZEN", str(c.exception)); open(pr, "w").write("Status: **FROZEN 1 Jan**\n")
        f = os.path.join(d, "x.jsonl"); open(f, "w").write("{}\n")
        with self.assertRaises(SystemExit) as c: S.check_gates(protocol=pr, pins={f: "0" * 40}, frame=f)
        self.assertIn("SHA-1", str(c.exception))
        with self.assertRaises(SystemExit) as c: S.check_gates(protocol=pr, pins={}, frame=f)
        self.assertIn("513", str(c.exception)); S.check_gates(protocol=pr, pins={}, frame=f, rows=None)

    def test_the_script_carries_no_secret_seed(self):
        src = open("build_r2_rating_sheets.py").read(); self.assertIn("secrets.token_hex", src); self.assertNotRegex(src, r"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])")


if __name__ == "__main__":
    unittest.main()
