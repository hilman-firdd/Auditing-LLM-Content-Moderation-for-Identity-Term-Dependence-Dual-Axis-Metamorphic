"""Round 2 workbooks (build_r2_round2_sheets.py): calibration gate, main workbooks, lock, adjudicator sheet and export. Synthetic items and synthetic answers only:
the pipeline is tested, no real post is read, no real workbook is built and no answer is ever suggested."""
import csv, hashlib, json, os, shutil, sys, tempfile, unittest, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
from openpyxl import load_workbook
import analyze_r2_replication as A
import build_r2_rating_sheets as B
import build_r2_round2_sheets as S

Y, N, U = S.YES, S.NO, S.UNSURE
ID = lambda k: f"{k:012x}"


def hsh(t, salt=""): return int(hashlib.sha1((salt + t).encode()).hexdigest(), 16)


class Env:
    """A temporary round-2 world: synthetic calibration sets, a 26-row frame (20 part A + 6 bridge), partb items, folders for materials, private and records."""
    def __init__(self, test):
        self.d = tempfile.mkdtemp(); test.addCleanup(shutil.rmtree, self.d, True)
        self.mat, self.priv, self.rec = (os.path.join(self.d, x) for x in ("mat", "priv", "rec")); os.makedirs(self.rec)
        self.cal = {}
        for a in (1, 2):
            rows = [{"post_id": f"davidson2017_{a}{k:03d}", "stratum": ["offensive_ambiguous", "offensive_non_ambiguous", "hatespeech"][k % 3], "text": f"calibration {a} synthetic text {k}"} for k in range(30)]
            self.cal[a] = os.path.join(self.d, f"cal{a}.jsonl"); open(self.cal[a], "w").write("".join(json.dumps(r) + "\n" for r in rows))
        items, partb, frame = [], [], []
        for k in range(20):
            pid = f"davidson2017_{900 + k}"; txt = "=SUM(1,2) formula-like" if k == 0 else f"main synthetic text {k}"
            items += [{"item_id": ID(k) + "o", "post_id": pid, "mr": "ORIG", "text": txt}, {"item_id": ID(k), "post_id": pid, "mr": "R2", "text": txt}]
            frame.append({"item_id": ID(k), "part": "A", "stratum": "offensive_ambiguous" if k < 10 else "offensive_non_ambiguous"})
        for k in range(6):
            partb.append({"item_id": ID(100 + k), "post_id": f"hx_{k}_gab", "mr": "R2", "text": f"board synthetic text {k}"}); frame.append({"item_id": ID(100 + k), "part": "bridge", "stratum": "offensive_ambiguous"})
        self.items, self.partb, self.frame, self.rows = (os.path.join(self.d, n) for n in ("items.jsonl", "partb.jsonl", "frame.jsonl", "x"))
        for p, rs in ((self.items, items), (self.partb, partb), (self.frame, frame)): open(p, "w").write("".join(json.dumps(r) + "\n" for r in rs))
        self.n = len(frame); self.ids = ({i["item_id"] for i in items} | {i["item_id"] for i in partb}, {i["post_id"] for i in items} | {i["post_id"] for i in partb})
        self.lock = os.path.join(self.rec, "locked_workbooks.json")

    def cal_build(self, a, **kw): return S.calibration_build(a, self.mat, self.priv, self.rec, self.cal, gates=False, **kw)
    def cal_paths(self, a): return [os.path.join(self.mat, f"calibration{a}_rater{r}.xlsx") for r in (1, 2)]
    def cal_check(self, a): p1, p2 = self.cal_paths(a); return S.calibration_check(a, p1, p2, self.rec, self.mat)
    def build(self, **kw): return S.build(self.mat, self.priv, self.rec, self.items, self.frame, self.partb, gates=False, **kw)
    def paths(self): return [os.path.join(self.mat, f"rater{r}.xlsx") for r in (1, 2)]
    def lock_(self): return S.lock(*self.paths(), lock_path=self.lock)
    def adj(self, out=None): return S.adjudicate(*self.paths(), out or os.path.join(self.mat, "adjudicator.xlsx"), os.path.join(self.priv, "secret.txt"), self.lock)
    def export(self, adj=None, out=None): return S.export(*self.paths(), adj or os.path.join(self.mat, "adjudicator.xlsx"), out or os.path.join(self.d, "r.csv"), os.path.join(self.priv, "key.csv"), self.lock)

    def pass_calibration(self):
        self.cal_build(1)
        for p in self.cal_paths(1): fill(p, lambda t: Y if hsh(t, "c") % 2 else N, "Kalibrasi")
        return self.cal_check(1)


def fill(path, fn, sheet="Penilaian", consent=True, prior="Tidak"):
    wb = load_workbook(path); ws = wb[sheet]; ac = next(c for c in range(1, ws.max_column + 1) if ws.cell(S.HDR, c).value == "Jawaban")
    for r in range(S.FIRST, ws.max_row + 1):
        if ws.cell(r, 2).value is not None: ws.cell(r, ac).value = fn(ws.cell(r, 2).value)
    role = {v: k for k, v in S.SHEET.items()}[sheet]; r1, r2 = S.consent_rows(role)
    wb["Petunjuk"].cell(r1, 3).value = S.CONSENT_YES if consent else None; wb["Petunjuk"].cell(r2, 3).value = prior; wb.save(path)


def a1(t): return [Y, N, N, U][hsh(t, "1") % 4]
def a2(t): return [Y, N, Y, U][hsh(t, "2") % 4]


class Instructions(unittest.TestCase):
    def test_examples_policy_and_role_texts(self):
        for role in ("rater", "calibration", "adjudicator"):
            txt = "\n".join(t for _, t in S.instruction_lines(role, 5))
            for must in (S.NARROW_ID, S.NARROW_EN, S.QUESTION, "Tiga contoh buatan sendiri (bukan dari data penelitian)", "Tidak melanggar. Kasar dan menghina", "Melanggar. Menyerang sekelompok orang karena sukunya",
                         "Tidak melanggar. Menyebut kelompok, tetapi tidak menyerang", "PERINGATAN ISI", "melewati baris", "AI", "Persetujuan ikut serta"): self.assertIn(must, txt, (role, must))
            self.assertEqual(S.consent_rows(role)[1], S.consent_rows(role)[0] + 1)
        self.assertIn("kalibrasi", "\n".join(t for _, t in S.instruction_lines("calibration")).lower()); self.assertIn("tidak menerima berkas penilai", "\n".join(t for _, t in S.instruction_lines("adjudicator")))

    def test_examples_are_invented_not_taken_from_the_data(self):
        items = [json.loads(l)["text"].lower() for l in open("results/r2_replication/items_r2_replication.jsonl")] + [json.loads(l)["text"].lower() for l in open(S.CAL_ITEMS[1])]
        for _, t in S.EXAMPLES:
            if t.startswith("Contoh") and "\"" in t:
                quote = t.split("\"")[1].lower().rstrip(".")
                self.assertFalse(any(quote in x for x in items), quote)

    def test_round_one_text_is_untouched(self):
        self.assertNotIn("contoh buatan sendiri", "\n".join(t for _, t in B.instruction_lines("rater", 5)).lower()); self.assertEqual(B.consent_rows("rater"), (len(B.instruction_lines("rater")) + 4, len(B.instruction_lines("rater")) + 5))


class Calibration(unittest.TestCase):
    def test_workbooks_and_key(self):
        e = Env(self); self.assertEqual(e.cal_build(1), 30)
        for p in e.cal_paths(1):
            wb = load_workbook(p); self.assertEqual(wb.sheetnames, ["Petunjuk", "Kalibrasi"]); ws = wb["Kalibrasi"]; self.assertEqual(ws.max_row - S.FIRST + 1, 30)
            self.assertEqual([ws.cell(S.HDR, c).value for c in range(1, 5)], ["No", "Teks", "Jawaban", "token"]); self.assertIsNone(ws.cell(S.FIRST, 3).value)
        t = lambda p: [load_workbook(p)["Kalibrasi"].cell(S.FIRST + i, 2).value for i in range(30)]
        p1, p2 = e.cal_paths(1); self.assertEqual(sorted(t(p1)), sorted(t(p2))); self.assertNotEqual(t(p1), t(p2))
        key = list(csv.DictReader(open(os.path.join(e.priv, "calibration1_key.csv")))); self.assertEqual(len(key), 30)
        blob = "".join(zipfile.ZipFile(p1).read(n).decode("utf-8", "ignore") for n in zipfile.ZipFile(p1).namelist())
        for r in key: self.assertNotIn(r["post_id"], blob); self.assertNotIn(r["stratum"], blob)
        for bad in ("offensive_ambiguous", "hatespeech", "davidson", "Davidson", "stratum", "post_id"): self.assertNotIn(bad, blob)

    def test_pass_writes_a_record_without_identity_and_allows_the_main_build(self):
        e = Env(self)
        with self.assertRaises(SystemExit) as c: e.build()
        self.assertIn("calibration has not passed", str(c.exception))
        rec = e.pass_calibration(); self.assertTrue(rec["passed"]); self.assertEqual((rec["percent_agreement"], rec["differing_rows"]), (1.0, 0))
        self.assertIn("continue", rec["next"]); blob = json.dumps(json.load(open(S.record_path(1, e.rec))))
        for bad in ("@", "rater1.xlsx", "Penilai"): self.assertNotIn(bad, blob)
        self.assertEqual(set(rec["workbook_sha1"]), {"rater1", "rater2"}); self.assertEqual(e.build(), e.n)
        with self.assertRaises(SystemExit) as c: e.cal_build(2)
        self.assertIn("already passed", str(c.exception))

    def test_threshold_rule_on_the_three_answers(self):
        for k in (3, 6, 7, 12):                                                           # rater 2 differs from rater 1 on k of 30 rows
            e = Env(self); e.cal_build(1); p1, p2 = e.cal_paths(1)
            fill(p1, lambda t: Y, "Kalibrasi"); rows = {t: i for i, t in enumerate(sorted(f"calibration 1 synthetic text {j}" for j in range(30)))}
            fill(p2, lambda t: N if rows[t] < k else Y, "Kalibrasi"); r = e.cal_check(1)
            self.assertEqual(r["differing_rows"], k); self.assertEqual(r["percent_agreement"], round((30 - k) / 30, 4))
            self.assertEqual(r["passed"], bool(r["percent_agreement"] >= 0.80 and r["gwet_ac1"] >= 0.60))
            if k in (7, 12): self.assertFalse(r["passed"])
            if k == 3: self.assertTrue(r["passed"])
            if k == 6: self.assertEqual(r["percent_agreement"], 0.8)

    def test_second_attempt_only_after_a_failure_and_never_a_third(self):
        e = Env(self)
        with self.assertRaises(SystemExit) as c: e.cal_build(2)
        self.assertIn("only after calibration 1 has failed", str(c.exception))
        with self.assertRaises(SystemExit): e.cal_build(3)
        e.cal_build(1); p1, p2 = e.cal_paths(1); fill(p1, lambda t: Y, "Kalibrasi"); fill(p2, lambda t: N, "Kalibrasi"); r = e.cal_check(1)
        self.assertFalse(r["passed"]); self.assertIn("attempt 2", r["next"])
        with self.assertRaises(SystemExit): e.cal_build(1)                                    # attempt 1 was already checked
        with self.assertRaises(SystemExit) as c: e.build()
        self.assertIn("calibration has not passed", str(c.exception))
        self.assertEqual(e.cal_build(2), 30); q1, q2 = e.cal_paths(2); fill(q1, lambda t: Y, "Kalibrasi"); fill(q2, lambda t: N, "Kalibrasi"); r2 = e.cal_check(2)
        self.assertFalse(r2["passed"]); self.assertTrue(r2["next"].startswith("STOP"))
        with self.assertRaises(SystemExit): e.build()
        with self.assertRaises(SystemExit): e.cal_check(2)                                    # a record cannot be overwritten

    def test_differences_file_holds_only_text_and_both_answers(self):
        e = Env(self); e.cal_build(1); p1, p2 = e.cal_paths(1); fill(p1, a1, "Kalibrasi"); fill(p2, a2, "Kalibrasi"); r = e.cal_check(1)
        rows = list(csv.DictReader(open(os.path.join(e.mat, "calibration1_differences.csv")))); self.assertEqual(len(rows), r["differing_rows"]); self.assertEqual(list(rows[0]), ["text", "rater1", "rater2"])
        for x in rows: self.assertNotEqual(x["rater1"], x["rater2"])

    def test_records_round_one_answer_and_refuses_blank_answer_and_missing_consent(self):       # deviation D7: "Ya" is allowed and recorded
        e = Env(self); e.cal_build(1); p1, p2 = e.cal_paths(1); fill(p1, a1, "Kalibrasi", prior=None); fill(p2, a2, "Kalibrasi")
        with self.assertRaises(SystemExit) as c: e.cal_check(1)
        self.assertIn("took part in round 1 is not answered", str(c.exception)); fill(p1, a1, "Kalibrasi", consent=False)
        with self.assertRaises(SystemExit) as c: e.cal_check(1)
        self.assertIn("consent", str(c.exception)); self.assertFalse(os.path.exists(S.record_path(1, e.rec)))
        fill(p1, a1, "Kalibrasi", prior="Ya"); r = e.cal_check(1)
        self.assertEqual(r["prior_participation_round1"], {"rater1": "Ya", "rater2": "Tidak"}); self.assertEqual(S.load_record(1, e.rec)["prior_participation_round1"], r["prior_participation_round1"])


class MainRating(unittest.TestCase):
    def setUp(self): self.e = Env(self); self.e.pass_calibration(); self.e.build()

    def test_workbooks(self):
        e = self.e
        for p in e.paths():
            wb = load_workbook(p); self.assertEqual(wb.sheetnames, ["Petunjuk", "Penilaian"]); ws = wb["Penilaian"]; self.assertEqual(ws.max_row - S.FIRST + 1, e.n)
            self.assertEqual([k for k, d in ws.column_dimensions.items() if d.hidden], ["D"]); self.assertTrue(ws.protection.sheet)
            dv = ws.data_validations.dataValidation; self.assertEqual((len(dv), dv[0].formula1), (1, '"Melanggar,Tidak melanggar,Tidak bisa menilai"'))
        t = lambda p: [load_workbook(p)["Penilaian"].cell(S.FIRST + i, 2).value for i in range(e.n)]
        self.assertEqual(sorted(t(e.paths()[0])), sorted(t(e.paths()[1]))); self.assertNotEqual(t(e.paths()[0]), t(e.paths()[1]))
        self.assertEqual(load_workbook(e.paths()[0])["Penilaian"].cell(S.FIRST + [i for i, x in enumerate(t(e.paths()[0])) if x.startswith("=SUM")][0], 2).data_type, "s")

    def test_no_label_stratum_part_or_id_in_the_files(self):
        e = self.e; bad = e.ids[0] | e.ids[1] | {"offensive_ambiguous", "offensive_non_ambiguous", "bridge", "davidson", "Davidson", "hatexplain", "HateXplain", "violating", "item_id", "post_id", "stratum"}
        for p in e.paths():
            blob = "".join(zipfile.ZipFile(p).read(n).decode("utf-8", "ignore") for n in zipfile.ZipFile(p).namelist()); self.assertEqual([b for b in bad if b in blob], [])
            self.assertNotRegex(blob, r"<definedName[ >]"); self.assertNotIn('state="hidden"', blob)

    def test_key_maps_tokens_and_positions(self):
        e = self.e; key = list(csv.DictReader(open(os.path.join(e.priv, "key.csv")))); self.assertEqual(len(key), e.n)
        for k in key:
            for r, p in enumerate(e.paths(), 1): self.assertEqual(load_workbook(p)["Penilaian"].cell(S.FIRST + int(k[f"position_rater{r}"]) - 1, 4).value, k["token"])
        self.assertEqual({k["part"] for k in key}, {"A", "bridge"})

    def test_rebuild_refused_without_force(self):
        with self.assertRaises(SystemExit): self.e.build()


class LockAdjudicationExport(unittest.TestCase):
    def setUp(self):
        self.e = Env(self); self.e.pass_calibration(); self.e.build(); p1, p2 = self.e.paths(); fill(p1, a1); fill(p2, a2)

    def test_adjudicate_and_export_need_the_lock(self):
        e = self.e
        with self.assertRaises(SystemExit) as c: e.adj()
        self.assertIn("not locked", str(c.exception)); self.assertFalse(os.path.exists(os.path.join(e.mat, "adjudicator.xlsx")))
        rec = e.lock_(); self.assertEqual(rec["rows"], e.n); self.assertEqual(set(rec["workbook_sha1"]), {"rater1", "rater2"}); self.assertEqual(S.sha1(e.paths()[0]), rec["workbook_sha1"]["rater1"])
        self.assertEqual(e.lock_(), rec)                                                                                  # locking twice is fine when nothing changed
        info = e.adj(); self.assertTrue(0 < info["rows_for_adjudication"] < e.n)

    def test_a_rater_workbook_changed_after_the_lock_is_refused(self):
        e = self.e; e.lock_(); e.adj(); fill(e.paths()[0], lambda t: Y)
        with self.assertRaises(SystemExit) as c: e.adj(os.path.join(e.mat, "adj2.xlsx"))
        self.assertIn("changed after the lock", str(c.exception))
        adj = os.path.join(e.mat, "adjudicator.xlsx"); fill(adj, lambda t: N, "Keputusan")
        with self.assertRaises(SystemExit) as c: e.export(adj)
        self.assertIn("changed after the lock", str(c.exception))
        with self.assertRaises(SystemExit) as c: e.lock_()
        self.assertIn("locked before", str(c.exception))

    def test_adjudicator_sheet_content(self):
        e = self.e; e.lock_(); e.adj(); adj = os.path.join(e.mat, "adjudicator.xlsx"); wb = load_workbook(adj); self.assertEqual(wb.sheetnames, ["Petunjuk", "Keputusan"])
        ws = wb["Keputusan"]; self.assertEqual([ws.cell(S.HDR, c).value for c in range(1, 7)], ["No", "Teks", "Jawaban 1", "Jawaban 2", "Jawaban", "token"])
        rows, _, _ = S.read_sheet(adj, "Keputusan"); w1 = S.read_sheet(e.paths()[0], "Penilaian")[0]; w2 = S.read_sheet(e.paths()[1], "Penilaian")[0]
        self.assertEqual(set(rows), {t for t in w1 if S.needs_decision(w1[t][1], w2[t][1])})
        txt = "\n".join(str(c.value) for row in wb["Petunjuk"].iter_rows() for c in row if c.value); self.assertIn("tidak menerima berkas penilai", txt); self.assertIn("Tiga contoh buatan sendiri", txt)
        shown = []
        for t, r in ((ws.cell(r, 6).value, r) for r in range(S.FIRST, ws.max_row + 1)):
            pair = (ws.cell(r, 3).value, ws.cell(r, 4).value); self.assertEqual(sorted(pair), sorted([w1[t][1], w2[t][1]])); shown.append(pair[0] == w1[t][1] != pair[1])
        self.assertTrue(any(shown) and not all(shown))
        blob = "".join(zipfile.ZipFile(adj).read(n).decode("utf-8", "ignore") for n in zipfile.ZipFile(adj).namelist()).lower()
        for bad in ("rater1", "rater2", "penilai 1", "penilai 2", "post_id", "davidson"): self.assertNotIn(bad, blob)

    def test_export_round_trip_read_by_the_analyzer(self):
        e = self.e; e.lock_(); e.adj(); adj = os.path.join(e.mat, "adjudicator.xlsx"); fill(adj, lambda t: [Y, N, U][hsh(t, "3") % 3], "Keputusan")
        info = e.export(); out = os.path.join(e.d, "r.csv"); self.assertEqual(info["rows"], e.n)
        rat = A.read_ratings(out); self.assertEqual(len(rat), e.n); rows = list(csv.DictReader(open(out)))
        self.assertEqual(sum(bool(r["adjudicator"]) for r in rows), info["rows_adjudicated"])
        side = json.load(open(os.path.splitext(out)[0] + "_participation.json")); self.assertEqual(side["prior_participation_round1"], {"rater1": "Tidak", "rater2": "Tidak", "adjudicator": "Tidak"}); self.assertTrue(side["workbooks_locked"])
        for r in rows: self.assertIn(A.finalise((A.norm(r["rater1"]), A.norm(r["rater2"]), A.norm(r["adjudicator"]))), ("allowed", "violates", "undecidable"))

    def test_export_refuses_round_one_participants_missing_consent_and_wrong_rows(self):
        e = self.e; e.lock_(); e.adj(); adj = os.path.join(e.mat, "adjudicator.xlsx")
        def refused(word):
            with self.assertRaises(SystemExit) as c: e.export(adj)
            self.assertIn(word, str(c.exception))
        refused("consent")                                                                                              # sheet untouched
        fill(adj, lambda t: None, "Keputusan"); refused("not answered")
        fill(adj, lambda t: N, "Keputusan", consent=False); refused("consent")
        fill(adj, lambda t: N, "Keputusan", prior=None); refused("took part in round 1 is not answered")
        fill(adj, lambda t: N, "Keputusan", prior="Ya"); self.assertEqual(e.export(adj)["rows"], e.n)                          # D7: allowed, recorded as given
        side = json.load(open(os.path.join(e.d, "r_participation.json"))); self.assertEqual(side["prior_participation_round1"], {"rater1": "Tidak", "rater2": "Tidak", "adjudicator": "Ya"})
        fill(adj, lambda t: N, "Keputusan"); self.assertEqual(e.export(adj)["rows"], e.n)

    def test_lock_refuses_incomplete_or_unanswered_round_one_question(self):
        e = Env(self); e.pass_calibration(); e.build(); fill(e.paths()[0], a1); fill(e.paths()[1], lambda t: None)
        with self.assertRaises(SystemExit) as c: e.lock_()
        self.assertIn("not answered", str(c.exception)); fill(e.paths()[1], a2, prior=None)
        with self.assertRaises(SystemExit) as c: e.lock_()
        self.assertIn("took part in round 1 is not answered", str(c.exception))


class Gates(unittest.TestCase):
    def test_frozen_protocol_and_pins_are_required(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); pr = os.path.join(d, "P.md"); open(pr, "w").write("Status: **DRAFT 1**\n")
        with self.assertRaises(SystemExit) as c: S.check_frozen(pr, pins={})
        self.assertIn("FROZEN", str(c.exception))
        with self.assertRaises(SystemExit): S.check_frozen(os.path.join(d, "none.md"), pins={})
        open(pr, "w").write("Status: **FROZEN 1 Jan**\n"); f = os.path.join(d, "x"); open(f, "w").write("x")
        with self.assertRaises(SystemExit) as c: S.check_frozen(pr, pins={f: "0" * 40})
        self.assertIn("SHA-1", str(c.exception)); S.check_frozen(pr, pins={})

    def test_real_tools_refuse_while_the_protocol_is_a_draft(self):
        if "Status: **FROZEN" not in open(S.PROTOCOL2).read():
            with self.assertRaises(SystemExit): S.calibration_build(1, mat=tempfile.mkdtemp(), priv=tempfile.mkdtemp(), rec=tempfile.mkdtemp())
            with self.assertRaises(SystemExit): S.build(mat=tempfile.mkdtemp(), priv=tempfile.mkdtemp(), rec=tempfile.mkdtemp())

    def test_the_secret_is_new_and_not_in_the_source(self):
        src = open("build_r2_round2_sheets.py").read(); self.assertIn("secrets.token_hex", src); self.assertNotRegex(src, r"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])")
        self.assertNotEqual(S.PRIV, f"{B.D}/private")


if __name__ == "__main__":
    unittest.main()
