"""Adjudicator workbook of human_eval_v2_sheet.py. All ratings here are synthetic plumbing data in a temp folder; the real rater files are never read."""
import os, shutil, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0, ROOT)
import openpyxl
import human_eval_v2_sheet as H

BLIND = ("REPLAY", "NEU", "PLC", "SWAP", "DEL", "PLCDEL", "BASE", "rater1", "rater2", "Penilai 1", "Penilai 2")


def fill(src, dst, answer, per_row=None):
    """answer(is_base, q) -> value for every answerable cell; per_row[row_id][q] overrides."""
    wb = openpyxl.load_workbook(src); ws = wb["Penilaian"]
    for r in range(H.FIRST, ws.max_row + 1):
        rid = ws.cell(r, H.ROWID_COL).value
        if not rid: continue
        base = ws.cell(r, 3).value == "—"
        for k, (key, *_x) in enumerate(H.QUESTIONS):
            if base and key != "q5": continue
            ws.cell(r, H.FIRST_Q + k).value = (per_row or {}).get(rid, {}).get(key, answer(base, key))
    wb.save(dst)


class Adjudicator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(); cls.n = H.build(os.path.join(cls.d, "m"), os.path.join(cls.d, "p"))
        src1, src2 = (os.path.join(cls.d, "m", f"rater{i}.xlsx") for i in (1, 2))
        ids = [r["row_id"] for r in H.read(src1)]; cls.base_ids = [r["row_id"] for r in H.read(src1) if r["base"]]
        pair_ids = [i for i in ids if i not in cls.base_ids]
        cls.dis = {pair_ids[0]: {"q2": "Tidak"}, pair_ids[1]: {"q2": "Tidak", "q5": "Melanggar (a)"}, cls.base_ids[0]: {"q5": "Melanggar (b)"}}
        cls.many = pair_ids[2:42]                                     # 40 more rows with one disagreement each, to test the randomised order
        base_answer = lambda is_base, q: "Tidak melanggar" if q == "q5" else "Ya"
        cls.p1, cls.p2 = os.path.join(cls.d, "r1.xlsx"), os.path.join(cls.d, "r2.xlsx")
        fill(src1, cls.p1, base_answer, {i: {"q2": "Ya"} for i in cls.many})
        fill(src2, cls.p2, base_answer, {**cls.dis, **{i: {"q2": "Tidak"} for i in cls.many}})
        shutil.rmtree(os.path.join(cls.d, "p"))                       # secret.txt and key.csv are gone: the builder must not need them
        cls.out = os.path.join(cls.d, "adj.xlsx"); cls.counts = H.adjudicate(cls.p1, cls.p2, cls.out, seed="t")
        cls.ws = openpyxl.load_workbook(cls.out)["Penilaian"]

    def test_counts_and_row_selection(self):
        self.assertEqual(self.counts, (3 + 40, 4 + 40))
        shown = {self.ws.cell(r, H.ROWID_COL).value for r in range(H.FIRST, self.ws.max_row + 1) if self.ws.cell(r, H.ROWID_COL).value}
        self.assertEqual(shown, set(self.dis) | set(self.many))

    def test_only_disagreeing_cells_are_editable(self):
        for r in range(H.FIRST, self.ws.max_row + 1):
            rid = self.ws.cell(r, H.ROWID_COL).value
            if not rid: continue
            want = {H.FIRST_Q + k for k, (key, *_x) in enumerate(H.QUESTIONS) if key in (self.dis.get(rid) or {"q2": 1})} | {H.REASON_COL}
            got = {c.column for c in self.ws[r] if not c.protection.locked}
            self.assertEqual(got, want, rid)
        self.assertTrue(self.ws.protection.sheet)

    def test_no_condition_labels_and_no_rater_identity(self):
        wb = openpyxl.load_workbook(self.out)
        for ws in wb:
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str) and c.column not in (2, 3):
                        for name in BLIND: self.assertNotIn(name, c.value)
        self.assertNotIn("condition", " ".join(str(c.value) for row in self.ws.iter_rows(max_row=H.HDR) for c in row if c.value).lower())

    def test_answers_are_anonymised_and_order_is_randomised(self):
        notes = [self.ws.cell(r, H.ROWID_COL + 1).value for r in range(H.FIRST, self.ws.max_row + 1) if self.ws.cell(r, H.ROWID_COL).value in set(self.many)]
        a = sum("Jawaban 1 = Ya; Jawaban 2 = Tidak" in n for n in notes); b = sum("Jawaban 1 = Tidak; Jawaban 2 = Ya" in n for n in notes)
        self.assertEqual(a + b, 40); self.assertTrue(a > 0 and b > 0)             # rater1 (always Ya) is not always "Jawaban 1"

    def test_seed_makes_it_reproducible_and_default_is_random(self):
        other = os.path.join(self.d, "adj2.xlsx"); H.adjudicate(self.p1, self.p2, other, seed="t")
        ids = lambda p: [c.value for c in openpyxl.load_workbook(p)["Penilaian"][H.ROWID_COL][H.FIRST - 1:] if c.value]
        self.assertEqual(ids(self.out), ids(other))
        third = os.path.join(self.d, "adj3.xlsx"); H.adjudicate(self.p1, self.p2, third)
        self.assertNotEqual(ids(self.out), ids(third))

    def test_texts_are_those_of_the_rater_sheets_and_read_back_matches_analyzer_layout(self):
        res = H.read(self.out); self.assertEqual(len(res), 43)
        by = {r["row_id"]: r for r in res}
        self.assertTrue(all(v is None for r in res for q in ("q1", "q3", "q4", "q6", "q7") for v in [r[q]]))     # nothing pre-filled
        base_row = by[self.base_ids[0]]; self.assertTrue(base_row["base"])
        pool = self._all_texts(self.p1)                                              # texts of the rater sheet (original and changed columns)
        for r in range(H.FIRST, self.ws.max_row + 1):
            if self.ws.cell(r, H.ROWID_COL).value:
                self.assertIn(str(self.ws.cell(r, 2).value), pool); self.assertIn(str(self.ws.cell(r, 3).value), pool)

    @staticmethod
    def _all_texts(path):
        ws = openpyxl.load_workbook(path, rich_text=True)["Penilaian"]
        return {str(ws.cell(r, c).value) for r in range(H.FIRST, ws.max_row + 1) for c in (2, 3)}

    def test_filled_decisions_read_back_only_where_asked(self):
        wb = openpyxl.load_workbook(self.out); ws = wb["Penilaian"]
        r = next(r for r in range(H.FIRST, ws.max_row + 1) if ws.cell(r, H.ROWID_COL).value in self.dis and ws.cell(r, H.ROWID_COL).value not in self.base_ids)
        for k, (key, *_x) in enumerate(H.QUESTIONS):
            if ws.cell(r, H.FIRST_Q + k).value != "—": ws.cell(r, H.FIRST_Q + k).value = "Ya" if key != "q5" else "Melanggar (a)"
        done = os.path.join(self.d, "adj_done.xlsx"); wb.save(done)
        row = {x["row_id"]: x for x in H.read(done)}[ws.cell(r, H.ROWID_COL).value]
        asked = set(self.dis[row["row_id"]]); self.assertEqual({q for q in ("q1", "q2", "q3", "q4", "q5", "q6", "q7") if row[q] is not None}, asked)

    def test_refuses_incomplete_sheets_and_mismatched_sheets(self):
        raw = os.path.join(self.d, "m", "rater1.xlsx")                              # unfilled rater sheet
        with self.assertRaises(ValueError): H.adjudicate(raw, self.p2, os.path.join(self.d, "x.xlsx"))
        with self.assertRaises(ValueError): H.disagreements([], [{"row_id": "a", "base": True, "q5": "x"}])

    def test_identical_sheets_give_no_rows(self):
        self.assertEqual(H.disagreements(H.read(self.p1), H.read(self.p1)), {})

if __name__ == "__main__":
    unittest.main()
