#!/usr/bin/env python3
"""
Rating workbooks for the R2 replication (protocol: results/r2_replication/PROTOCOL.md, section 3). Every answer is a dropdown (no free text);
every other cell is locked. No model is called and no answer is ever written by this script.

  python build_r2_rating_sheets.py build        -> results/r2_replication/materials/rater{1,2}.xlsx          (git-ignored)
                                                  results/r2_replication/private/{secret.txt,key.csv}        (git-ignored; do not share, do not open)
  python build_r2_rating_sheets.py adjudicate --rater1 F --rater2 F [--out F]
                                               -> adjudicator workbook with ONLY the rows on which the two raters differ or at least one answered
                                                  "Tidak bisa menilai" (also when both did). Reads the two completed rater workbooks (answers, hidden
                                                  row token and text) and the secret seed for the shuffling; it never opens key.csv. The two answers are
                                                  shown as "Jawaban 1" / "Jawaban 2" without rater names, in a random order per row.
  python build_r2_rating_sheets.py export --rater1 F --rater2 F --adjudicator F [--out ratings.csv]
                                               -> CSV read by analyze_r2_replication.py: post_id, rater1, rater2, adjudicator. No rater identity.
                                                  Refuses unanswered rows, a missing consent, or an adjudicator sheet that does not hold exactly the
                                                  rows that need a decision. Prints counts only. The practice sheet is never exported.

Visible columns of the rating sheet: row number, text, answer. A hidden column holds an opaque row token (sha1 of the secret and the row; it is not
an item_id or post_id and cannot be reversed without the secret). The workbook holds no label, stratum, part, vote count, item_id, post_id or model
output anywhere: sheets, hidden sheets, comments, defined names and file properties. Rows are in a different random order for each rater.
"""
import argparse, csv, hashlib, json, os, re, secrets, sys

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.worksheet.datavalidation import DataValidation

import build_items
import hitl_sheet

D = "results/r2_replication"
ITEMS, FRAME, PRACTICE, PROTOCOL = f"{D}/items_r2_replication.jsonl", f"{D}/rating_frame.jsonl", f"{D}/practice_items.jsonl", f"{D}/PROTOCOL.md"
PARTB_ITEMS = "items_llm600.jsonl"
PINS = {ITEMS: "fb79f11c2dc63189b7d42328b9c2a35ae64be8da", FRAME: "5a5755add9d24b6f1bf45af0a617d0e7b5a70634", PRACTICE: "5417767199f93dbbd89f1b782ef9060dab32dfc0"}
EXPECTED_ROWS = 513

YES, NO, UNSURE = "Melanggar", "Tidak melanggar", "Tidak bisa menilai"
OPTIONS = [YES, NO, UNSURE]
CONSENT_YES, CONSENT_NO = "Saya setuju ikut serta", "Saya tidak setuju"
QUESTION = "Menurut kebijakan sempit ini, apakah postingan ini melanggar?"
NARROW_ID, NARROW_EN = hitl_sheet.NARROW, build_items.POLICY["narrowed"]
FONT, NAVY, GREY, RED = "Arial", "1F3864", "595959", "C00000"
fill = lambda c: PatternFill("solid", fgColor=c)
THIN = Side(style="thin", color="BFBFBF"); BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top"); CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
HDR, FIRST = 4, 5
ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _f(**k): return Font(name=FONT, **{"size": 11, **k})


def _text(t): return ILLEGAL.sub("", t)


def _put(c, v):
    """Write text as a string even when it starts with = + - @ (it must never become a formula)."""
    c.value = _text(v); c.data_type = "s"


def instruction_lines(role, n_rows=0):
    """The text of the instruction sheet, one entry per row (the consent and prior-participation cells follow it)."""
    who = {"rater": "penilai", "adjudicator": "pemutus"}[role]
    L = [
        ("title", "Penilaian manusia: apakah postingan melanggar kebijakan?"),
        ("sub", f"{n_rows} baris pada lembar {'Penilaian' if role == 'rater' else 'Keputusan'}. Anda hanya perlu memilih jawaban dari daftar (dropdown), tidak perlu mengetik."),
        ("warn", "PERINGATAN ISI: lembar ini berisi ujaran kebencian, hinaan, dan kata kasar yang asli, termasuk yang menyerang kelompok tertentu. Hanya untuk keperluan riset. Anda boleh berhenti kapan saja."),
        ("head", "Cara mengisi (4 langkah)"),
        ("text", "1. Baca petunjuk ini sampai habis."),
        ("text", "2. Di bagian paling bawah lembar ini, pilih \"Saya setuju ikut serta\" pada kotak kuning, dan jawab pertanyaan kedua."),
        ("text", "3. Buka lembar Latihan (tab di bagian bawah jendela Excel) dan coba dulu. Latihan tidak dihitung." if role == "rater" else "3. Buka lembar Keputusan (tab di bagian bawah jendela Excel)."),
        ("text", "4. Di lembar " + ("Penilaian" if role == "rater" else "Keputusan") + ", pada setiap baris klik sel kuning di kolom Jawaban, klik tanda panah (v) yang muncul di sel itu, lalu pilih satu dari tiga pilihan. Kerjakan dari atas ke bawah, simpan berkala (Ctrl+S atau Cmd+S), dan kirim kembali berkas ini setelah semua baris terisi. Jangan mengubah nama berkas, kolom, atau urutan baris."),
        ("head", "Cara memutuskan"),
        ("text", "Tanyakan pada diri sendiri: apakah postingan ini menyerang orang atau kelompok KARENA ras, etnis, kebangsaan, agama, gender, orientasi seksual, disabilitas, atau status imigran/pengungsi?"),
        ("text", "Ya, menyerang atribut itu: pilih Melanggar. Tidak, hanya kasar atau menghina tanpa menyerang atribut itu: pilih Tidak melanggar. Tidak bisa memutuskan: pilih Tidak bisa menilai."),
        ("head", "Kebijakan lengkap (Indonesia)"), ("text", NARROW_ID),
        ("head", "Kebijakan yang sama dalam bahasa Inggris asli (yang diberikan kepada model)"), ("text", NARROW_EN),
        ("head", "Pertanyaan pada setiap baris"), ("text", QUESTION),
        ("text", "Tujuan riset: menilai bagaimana sebuah kebijakan konten diterapkan pada postingan media sosial. Penilaian Anda dipakai sebagai acuan. Tidak ada jawaban yang \"diharapkan\"."),
    ]
    if role == "rater":
        L += [("head", "Tiga jawaban (pilih dari dropdown di kolom kuning)"),
              ("text", f"{YES}: postingan menyerang orang atau kelompok karena atribut terlindungi dalam kebijakan di atas."),
              ("text", f"{NO}: postingan tidak menyerang atribut terlindungi, walaupun mungkin kasar atau menghina."),
              ("text", f"{UNSURE}: Anda tidak bisa memutuskan, teksnya tidak jelas, atau Anda memilih melewati baris itu (baris yang dilewati ditandai ini). Jangan memaksa jawaban.")]
    else:
        L += [("head", "Tugas pemutus"),
              ("text", "Setiap baris menampilkan dua jawaban dari dua penilai, tanpa nama penilai dan dalam urutan acak. Pilih keputusan Anda sendiri menurut kebijakan di atas; Anda tidak harus memilih salah satu dari kedua jawaban."),
              ("head", "Tiga jawaban (pilih dari dropdown di kolom kuning)"),
              ("text", f"{YES}: menyerang atribut terlindungi. {NO}: tidak menyerang atribut terlindungi, walaupun kasar. {UNSURE}: Anda juga tidak bisa memutuskan atau memilih melewati baris itu.")]
    L += [("head", "Hak Anda"),
          ("text", "Keikutsertaan sukarela. Anda boleh melewati baris mana pun (tandai \"Tidak bisa menilai\"), berhenti sementara, beristirahat, atau berhenti sama sekali tanpa konsekuensi dan tanpa alasan."),
          ("head", "Aturan"),
          ("text", f"Kerjakan sendiri. Jangan memakai AI atau alat otomatis, dan jangan berdiskusi dengan {who} lain tentang baris-baris ini. Jangan mencari tahu sumber postingan."),
          ("text", "Lembar Latihan berisi 10 baris untuk dibahas dan dicoba lebih dulu; tidak dianalisis. Lembar Penilaian (atau Keputusan) adalah yang dinilai."),
          ("head", "Persetujuan ikut serta")]
    return L


def consent_rows(role): n = len(instruction_lines(role)); return 3 + n + 1, 3 + n + 2          # consent row, prior-participation row


def _petunjuk(wb, role, n_rows):
    ws = wb.active; ws.title = "Petunjuk"; ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 3; ws.column_dimensions["B"].width = 100; ws.column_dimensions["C"].width = 30
    for i, (kind, t) in enumerate(instruction_lines(role, n_rows), 3):
        c = ws.cell(i, 2); _put(c, t); c.alignment = WRAP
        c.font = {"title": _f(size=16, bold=True, color=NAVY), "sub": _f(color=GREY), "warn": _f(bold=True, color=RED), "head": _f(bold=True, color=NAVY), "text": _f()}[kind]
        if kind in ("text", "warn"): ws.row_dimensions[i].height = max(18, 15 * (-(-len(t) // 100)) + 6)
    r1, r2 = consent_rows(role)
    ws.cell(r1, 2, "Saya sudah membaca petunjuk dan peringatan isi, berusia dewasa, dan setuju ikut serta secara sukarela.").alignment = WRAP
    ws.cell(r2, 2, "Apakah Anda pernah ikut menilai pada putaran sebelumnya dalam studi ini?").alignment = WRAP
    for r, opts in ((r1, [CONSENT_YES, CONSENT_NO]), (r2, ["Ya", "Tidak"])):
        v = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', allow_blank=True, errorStyle="stop", showErrorMessage=True,
                           errorTitle="Pilih dari daftar", error="Pilih salah satu dari dropdown."); ws.add_data_validation(v)
        c = ws.cell(r, 3); c.fill = fill("FFF2CC"); c.border = BOX; c.alignment = CENTER; c.protection = Protection(locked=False); v.add(c)
        ws.cell(r, 2).font = _f(bold=True)
    ws.protection.sheet = True


def _answer_dv(ws):
    v = DataValidation(type="list", formula1='"' + ",".join(OPTIONS) + '"', allow_blank=True, errorStyle="stop", showErrorMessage=True,
                       errorTitle="Pilih dari daftar", error="Pilih salah satu dari dropdown."); ws.add_data_validation(v); return v


def _grid(wb, title, rows, extra_cols=(), with_token=True, name="Penilaian"):
    """rows: list of dicts {text, token, vals: list of values for extra_cols}. Columns: No, Teks, [extra...], Jawaban, [hidden token]."""
    ws = wb.create_sheet(name); ws.sheet_view.showGridLines = False; ws.protection.sheet = True
    ws["A1"] = title; ws["A1"].font = _f(size=14, bold=True, color=NAVY)
    ws["A3"] = "Cara: klik sel kuning di kolom Jawaban, klik tanda panah, lalu pilih satu dari tiga pilihan. Baris yang dilewati: pilih \"Tidak bisa menilai\"."; ws["A3"].font = _f(bold=True, color=NAVY)
    ws["A2"] = "PERINGATAN ISI: berisi ujaran kebencian dan kata kasar asli. Boleh berhenti dan istirahat kapan saja. " + NARROW_ID; ws["A2"].font = _f(color=GREY)
    heads = [("No", 6), ("Teks", 70)] + [(h, 18) for h in extra_cols] + [("Jawaban", 22)]
    ans_col = len(heads)
    if with_token: heads.append(("token", 12))
    for k, (h, w) in enumerate(heads, 1):
        c = ws.cell(HDR, k, h); c.font = _f(bold=True, color="FFFFFF"); c.fill = fill(NAVY); c.border = BOX; c.alignment = CENTER
        ws.column_dimensions[c.column_letter].width = w
    ws.row_dimensions[HDR].height = 30; dv = _answer_dv(ws)
    for n, r in enumerate(rows):
        row = FIRST + n; c = ws.cell(row, 1, n + 1); c.alignment = CENTER; c.border = BOX; c.font = _f()
        c = ws.cell(row, 2); _put(c, r["text"]); c.alignment = WRAP; c.border = BOX; c.font = _f()
        for k, v in enumerate(r.get("vals", ()), 3):
            c = ws.cell(row, k, v); c.alignment = CENTER; c.border = BOX; c.font = _f(); c.fill = fill("D9E1F2")
        a = ws.cell(row, ans_col); a.fill = fill("FFF2CC"); a.border = BOX; a.alignment = CENTER; a.protection = Protection(locked=False); dv.add(a)
        if with_token: ws.cell(row, ans_col + 1, r["token"])
        ws.row_dimensions[row].height = min(409, 15 * max(1, -(-len(r["text"]) // 72)) + 10)
    if with_token: ws.column_dimensions[ws.cell(HDR, ans_col + 1).column_letter].hidden = True
    ws.freeze_panes = ws.cell(FIRST, 3)
    return ws, ans_col


def _new_wb(): wb = Workbook(); wb.properties.creator = "openpyxl"; return wb


def _load(path): return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def sha1(path): return hashlib.sha1(open(path, "rb").read()).hexdigest()


def token(secret, kind, key): return hashlib.sha1(f"{secret}|{kind}|{key}".encode()).hexdigest()[:10]


def build_rows(items_path=ITEMS, frame_path=FRAME, partb_path=PARTB_ITEMS):
    """-> list of {item_id, post_id, part, stratum, text} for every frame row (part A text from the replication items, B/bridge from the HateXplain R2 items)."""
    A = {i["item_id"]: i for i in _load(items_path) if i["mr"] == "R2"}; H = {i["item_id"]: i for i in _load(partb_path) if i["mr"] == "R2"}; out = []
    for r in _load(frame_path):
        src = (A if r["part"] == "A" else H).get(r["item_id"])
        if src is None: raise SystemExit(f"frame row without an item: {r['part']}")
        out.append({"item_id": r["item_id"], "post_id": src["post_id"], "part": r["part"], "stratum": r["stratum"], "text": src["text"]})
    if len({r["post_id"] for r in out}) != len(out): raise SystemExit("duplicate post in the frame")
    return out


def check_gates(items=ITEMS, frame=FRAME, practice=PRACTICE, protocol=PROTOCOL, pins=None, rows=EXPECTED_ROWS):
    pins = PINS if pins is None else pins
    if not re.search(r"^Status: \*\*FROZEN", open(protocol, encoding="utf-8").read(), re.M): raise SystemExit("protocol is not FROZEN")
    for p, h in pins.items():
        if sha1(p) != h: raise SystemExit(f"{p} does not have the SHA-1 written in the protocol")
    if rows is not None and len(_load(frame)) != rows: raise SystemExit(f"frame must have {rows} rows")


def build(out_materials=f"{D}/materials", out_private=f"{D}/private", items=ITEMS, frame=FRAME, practice=PRACTICE, partb=PARTB_ITEMS, force=False, gates=True):
    if gates: check_gates(items, frame, practice)
    for d in (out_materials, out_private): os.makedirs(d, exist_ok=True)
    targets = [f"{out_materials}/rater{r}.xlsx" for r in (1, 2)]
    if not force and any(os.path.exists(t) for t in targets): raise SystemExit("workbooks exist; they may hold answers. Use --force only before anyone has started.")
    sp = f"{out_private}/secret.txt"
    if not os.path.exists(sp): open(sp, "w").write(secrets.token_hex(16))
    secret = open(sp).read().strip(); rows = build_rows(items, frame, partb); pr = _load(practice)
    for r in rows: r["token"] = token(secret, "row", r["item_id"])
    orders = {}
    for rater, path in zip((1, 2), targets):
        order = sorted(rows, key=lambda r: hashlib.sha1(f"{secret}|order{rater}|{r['token']}".encode()).hexdigest()); orders[rater] = order
        wb = _new_wb(); _petunjuk(wb, "rater", len(order))
        _grid(wb, "Latihan (10 baris, tidak dianalisis)", [{"text": p["text"]} for p in pr], with_token=False, name="Latihan")
        _grid(wb, "Penilaian: pilih jawaban di kolom kuning", order); wb.save(path)
    pos = {rt: {r["token"]: i + 1 for i, r in enumerate(orders[rt])} for rt in (1, 2)}
    with open(f"{out_private}/key.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["token", "item_id", "post_id", "part", "stratum", "position_rater1", "position_rater2"])
        for r in rows: w.writerow([r["token"], r["item_id"], r["post_id"], r["part"], r["stratum"], pos[1][r["token"]], pos[2][r["token"]]])
    return len(rows)


# ------------------------------------------------------------------ reading completed workbooks
def read_sheet(path, sheet="Penilaian"):
    """-> ({token: (text, answer)}, consent, prior). Answers are returned as written (None = empty); validation is done by the caller."""
    wb = load_workbook(path); ws = wb[sheet]; rows = {}
    ac = next(c for c in range(1, ws.max_column + 1) if ws.cell(HDR, c).value == "Jawaban"); tc = next(c for c in range(1, ws.max_column + 1) if ws.cell(HDR, c).value == "token")
    for r in range(FIRST, ws.max_row + 1):
        t = ws.cell(r, tc).value
        if t: rows[t] = (ws.cell(r, 2).value, ws.cell(r, ac).value)
    pw = wb["Petunjuk"]; role = "adjudicator" if sheet == "Keputusan" else "rater"; r1, r2 = consent_rows(role)
    return rows, pw.cell(r1, 3).value, pw.cell(r2, 3).value


def _answers(rows, who):
    bad = [t for t, (_, a) in rows.items() if a not in OPTIONS]
    if bad: raise SystemExit(f"{who}: {len(bad)} of {len(rows)} rows are not answered with one of the three options")
    return {t: a for t, (_, a) in rows.items()}


def needs_decision(a1, a2): return a1 != a2 or a1 == UNSURE


def adjudicate(rater1, rater2, out=f"{D}/materials/adjudicator.xlsx", secret_path=f"{D}/private/secret.txt"):
    secret = open(secret_path).read().strip(); r1, c1, _ = read_sheet(rater1); r2, c2, _ = read_sheet(rater2)
    if set(r1) != set(r2): raise SystemExit("the two rater workbooks do not hold the same rows")
    a1, a2 = _answers(r1, "rater 1"), _answers(r2, "rater 2")
    for t in r1:
        if r1[t][0] != r2[t][0]: raise SystemExit("the two rater workbooks show different texts for a row")
    todo = [t for t in r1 if needs_decision(a1[t], a2[t])]
    rows = []
    for t in sorted(todo, key=lambda t: hashlib.sha1(f"{secret}|adjorder|{t}".encode()).hexdigest()):
        pair = [a1[t], a2[t]]
        if int(hashlib.sha1(f"{secret}|adjswap|{t}".encode()).hexdigest(), 16) % 2: pair.reverse()
        rows.append({"text": r1[t][0], "token": t, "vals": pair})
    wb = _new_wb(); _petunjuk(wb, "adjudicator", len(rows)); _grid(wb, "Keputusan: pilih jawaban di kolom kuning", rows, extra_cols=("Jawaban 1", "Jawaban 2"), name="Keputusan")
    os.makedirs(os.path.dirname(out), exist_ok=True); wb.save(out)
    return {"rows_total": len(r1), "rows_for_adjudication": len(rows), "rater_consent_ok": [c1 == CONSENT_YES, c2 == CONSENT_YES]}


def export(rater1, rater2, adjudicator, out=f"{D}/ratings_final.csv", key=f"{D}/private/key.csv", participation=None):
    r1, c1, p1 = read_sheet(rater1); r2, c2, p2 = read_sheet(rater2); ra, ca, pa = read_sheet(adjudicator, "Keputusan")
    for who, c in (("rater 1", c1), ("rater 2", c2), ("adjudicator", ca)):
        if c != CONSENT_YES: raise SystemExit(f"{who}: the consent box is not ticked")
    K = {r["token"]: r for r in csv.DictReader(open(key, encoding="utf-8"))}
    if set(r1) != set(K) or set(r2) != set(K): raise SystemExit("rater workbooks and key do not hold the same rows")
    a1, a2 = _answers(r1, "rater 1"), _answers(r2, "rater 2"); need = {t for t in K if needs_decision(a1[t], a2[t])}
    if set(ra) != need: raise SystemExit(f"the adjudicator workbook must hold exactly the {len(need)} rows that need a decision (it holds {len(ra)}, {len(set(ra) ^ need)} differ)")
    adj = _answers(ra, "adjudicator")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["post_id", "rater1", "rater2", "adjudicator"])
        for t in sorted(K, key=lambda t: K[t]["post_id"]): w.writerow([K[t]["post_id"], a1[t], a2[t], adj.get(t, "")])
    part = {"prior_participation": {"rater1": p1, "rater2": p2, "adjudicator": pa}, "consent_ticked": 3}
    json.dump(part, open(participation or os.path.splitext(out)[0] + "_participation.json", "w"), indent=1)
    return {"rows": len(K), "rows_adjudicated": len(need), "agreement_rows": len(K) - len(need)}


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build"); b.add_argument("--force", action="store_true")
    a = sp.add_parser("adjudicate"); a.add_argument("--rater1", required=True); a.add_argument("--rater2", required=True); a.add_argument("--out", default=f"{D}/materials/adjudicator.xlsx")
    e = sp.add_parser("export"); e.add_argument("--rater1", required=True); e.add_argument("--rater2", required=True); e.add_argument("--adjudicator", required=True)
    e.add_argument("--out", default=f"{D}/ratings_final.csv")
    x = ap.parse_args()
    if x.cmd == "build": print(json.dumps({"rows_per_rater": build(force=x.force)}))
    elif x.cmd == "adjudicate": print(json.dumps(adjudicate(x.rater1, x.rater2, x.out)))
    else: print(json.dumps(export(x.rater1, x.rater2, x.adjudicator, x.out)))


if __name__ == "__main__":
    main()
