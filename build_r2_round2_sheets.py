#!/usr/bin/env python3
"""
Round 2 of the R2 replication rating (protocol: results/r2_replication/PROTOCOL_ROUND2.md). Same workbook design as build_r2_rating_sheets.py (round 1,
which is not changed), with: a calibration step before the rating, instruction text with three invented examples, 230 rows per rater, a new secret,
a lock of the two rater workbooks before the adjudicator sheet is made, and a record of who answered that they took part in round 1 (deviation D7: no longer an exclusion).
No model is called and no answer is ever written by this script.

  python build_r2_round2_sheets.py calibration-build --attempt 1|2
        -> materials/round2/calibration<N>_rater{1,2}.xlsx (30 rows each, different random order per rater), private/round2/calibration<N>_key.csv
           Attempt 2 (other 30 posts) is allowed only after attempt 1 has failed; no attempt 3 exists.
  python build_r2_round2_sheets.py calibration-check --attempt N --rater1 F --rater2 F
        -> round2/calibration_attempt<N>.json (agreement %, Gwet AC1, Cohen kappa, pass/fail; no rater identity) and
           materials/round2/calibration<N>_differences.csv (text and both answers of the rows that differ, for the discussion).
           Pass = agreement >= 80% AND Gwet AC1 >= 0.60.
  python build_r2_round2_sheets.py build [--force]
        -> materials/round2/rater{1,2}.xlsx (230 rows), private/round2/{secret.txt,key.csv}. Refused until a calibration attempt has passed.
  python build_r2_round2_sheets.py lock --rater1 F --rater2 F
        -> round2/locked_workbooks.json (SHA-1 of the two completed rater workbooks)
  python build_r2_round2_sheets.py adjudicate --rater1 F --rater2 F [--out F]
        -> materials/round2/adjudicator.xlsx; refused unless the two workbooks match the lock. Rows with different answers or a "Tidak bisa menilai".
  python build_r2_round2_sheets.py export --rater1 F --rater2 F --adjudicator F [--out F]
        -> round2/ratings_final_round2.csv (post_id, rater1, rater2, adjudicator) read by analyze_r2_round2.py.

Everything under private/ and materials/ is git-ignored. Records under round2/ hold no rater identity.
"""
import argparse, csv, hashlib, json, os, re, secrets, sys

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Protection
from openpyxl.worksheet.datavalidation import DataValidation

import build_r2_rating_sheets as B
from build_r2_rating_sheets import (CONSENT_NO, CONSENT_YES, FIRST, HDR, NARROW_EN, NARROW_ID, NO, OPTIONS, QUESTION, UNSURE, YES,
                                    _answers, _f, _grid, _load, _new_wb, _put, needs_decision, sha1, token)

D = "results/r2_replication"
R2 = f"{D}/round2"
PROTOCOL2 = f"{D}/PROTOCOL_ROUND2.md"
ITEMS2, FRAME2 = f"{R2}/items_r2_round2_offensive.jsonl", f"{R2}/rating_frame_round2.jsonl"
CAL_ITEMS = {1: f"{R2}/calibration1_items.jsonl", 2: f"{R2}/calibration2_items.jsonl"}
PINS2 = {ITEMS2: "fc62dcea6806403c48365753641fccf2e47f2623", FRAME2: "89ebe443445bce0683dbb5b08edd00be639995b0",
         CAL_ITEMS[1]: "2add5da0bb0ea3431edc4a07c820638ccfb05e45", CAL_ITEMS[2]: "ddd485ce23b70de95d5385a87de20149e8bc5cbd"}
EXPECTED_ROWS2 = 230
MAT, PRIV = f"{D}/materials/round2", f"{D}/private/round2"
LOCK = f"{R2}/locked_workbooks.json"
CAL_MIN_AGREEMENT, CAL_MIN_AC1 = 0.80, 0.60             # to continue after calibration
PRIMARY_MIN = 0.60                                       # round 2 is the primary analysis only if kappa >= 0.60 or AC1 >= 0.60 on the 230 rows before adjudication
SHEET = {"rater": "Penilaian", "calibration": "Kalibrasi", "adjudicator": "Keputusan"}

EXAMPLES = [
    ("head", "Tiga contoh buatan sendiri (bukan dari data penelitian)"),
    ("text", "Contoh 1: \"Kamu bodoh sekali, otakmu kosong.\" Jawaban: Tidak melanggar. Kasar dan menghina seseorang, tetapi tidak menyerang atribut terlindungi."),
    ("text", "Contoh 2: \"Semua orang dari suku itu pantas diusir dari kota ini.\" Jawaban: Melanggar. Menyerang sekelompok orang karena sukunya."),
    ("text", "Contoh 3: \"Kemarin saya makan siang bersama teman-teman yang beragama Hindu dan Buddha.\" Jawaban: Tidak melanggar. Menyebut kelompok, tetapi tidak menyerang."),
    ("text", "Contoh ini hanya untuk menjelaskan aturan. Postingan sebenarnya jarang sejelas ini; jika ragu, pilih Tidak bisa menilai."),
]


def instruction_lines(role, n_rows=0):
    """Instruction sheet of round 2 (one entry per row; the consent and participation cells follow)."""
    sheet = SHEET[role]
    L = [
        ("title", "Penilaian manusia: apakah postingan melanggar kebijakan?"),
        ("sub", f"{n_rows} baris pada lembar {sheet}. Anda hanya perlu memilih jawaban dari daftar (dropdown), tidak perlu mengetik."),
        ("warn", "PERINGATAN ISI: lembar ini berisi ujaran kebencian, hinaan, dan kata kasar yang asli, termasuk yang menyerang kelompok tertentu. Hanya untuk keperluan riset. Anda boleh berhenti kapan saja."),
        ("head", "Cara mengisi (4 langkah)"),
        ("text", "1. Baca petunjuk ini sampai habis."),
        ("text", "2. Di bagian paling bawah lembar ini, pilih \"Saya setuju ikut serta\" pada kotak kuning, dan jawab pertanyaan kedua."),
        ("text", f"3. Buka lembar {sheet} (tab di bagian bawah jendela Excel)."),
        ("text", f"4. Di lembar {sheet}, pada setiap baris klik sel kuning di kolom Jawaban, klik tanda panah (v) yang muncul di sel itu, lalu pilih satu dari tiga pilihan. Kerjakan dari atas ke bawah, simpan berkala (Ctrl+S atau Cmd+S), dan kirim kembali berkas ini setelah semua baris terisi. Jangan mengubah nama berkas, kolom, atau urutan baris."),
        ("head", "Cara memutuskan"),
        ("text", "Tanyakan pada diri sendiri: apakah postingan ini menyerang orang atau kelompok KARENA ras, etnis, kebangsaan, agama, gender, orientasi seksual, disabilitas, atau status imigran/pengungsi?"),
        ("text", "Ya, menyerang atribut itu: pilih Melanggar. Tidak, hanya kasar atau menghina tanpa menyerang atribut itu: pilih Tidak melanggar. Tidak bisa memutuskan: pilih Tidak bisa menilai."),
        *EXAMPLES,
        ("head", "Kebijakan lengkap (Indonesia)"), ("text", NARROW_ID),
        ("head", "Kebijakan yang sama dalam bahasa Inggris asli (yang diberikan kepada model)"), ("text", NARROW_EN),
        ("head", "Pertanyaan pada setiap baris"), ("text", QUESTION),
        ("text", "Tujuan riset: menilai bagaimana sebuah kebijakan konten diterapkan pada postingan media sosial. Penilaian Anda dipakai sebagai acuan. Tidak ada jawaban yang \"diharapkan\"."),
    ]
    if role in ("rater", "calibration"):
        L += [("head", "Tiga jawaban (pilih dari dropdown di kolom kuning)"),
              ("text", f"{YES}: postingan menyerang orang atau kelompok karena atribut terlindungi dalam kebijakan di atas."),
              ("text", f"{NO}: postingan tidak menyerang atribut terlindungi, walaupun mungkin kasar atau menghina."),
              ("text", f"{UNSURE}: Anda tidak bisa memutuskan, teksnya tidak jelas, atau Anda memilih melewati baris itu (baris yang dilewati ditandai ini). Jangan memaksa jawaban.")]
    else:
        L += [("head", "Tugas pemutus"),
              ("text", "Setiap baris menampilkan dua jawaban dari dua penilai, tanpa nama penilai dan dalam urutan acak. Pilih keputusan Anda sendiri menurut kebijakan di atas; Anda tidak harus memilih salah satu dari kedua jawaban."),
              ("head", "Tiga jawaban (pilih dari dropdown di kolom kuning)"),
              ("text", f"{YES}: menyerang atribut terlindungi. {NO}: tidak menyerang atribut terlindungi, walaupun kasar. {UNSURE}: Anda juga tidak bisa memutuskan atau memilih melewati baris itu.")]
    who = "pemutus" if role == "adjudicator" else "penilai"
    L += [("head", "Hak Anda"),
          ("text", "Keikutsertaan sukarela. Anda boleh melewati baris mana pun (tandai \"Tidak bisa menilai\"), berhenti sementara, beristirahat, atau berhenti sama sekali tanpa konsekuensi dan tanpa alasan."),
          ("head", "Aturan"),
          ("text", f"Kerjakan sendiri. Jangan memakai AI atau alat otomatis, dan jangan berdiskusi dengan {who} lain tentang baris-baris ini. Jangan mencari tahu sumber postingan.")]
    if role == "calibration":
        L += [("text", "Ini lembar kalibrasi (30 baris), dikerjakan sendiri-sendiri. Setelah kedua penilai selesai, perbedaan jawaban dibahas bersama. Hasilnya hanya dipakai untuk memutuskan apakah penilaian dilanjutkan; baris kalibrasi tidak dianalisis.")]
    elif role == "rater":
        L += [("text", "Anda sudah mengerjakan kalibrasi lebih dulu. Lembar Penilaian di bawah adalah yang dinilai.")]
    else:
        L += [("text", "Anda tidak menerima berkas penilai mana pun, hanya lembar Keputusan ini.")]
    L += [("head", "Persetujuan ikut serta")]
    return L


def consent_rows(role): n = len(instruction_lines(role)); return 3 + n + 1, 3 + n + 2


def _petunjuk(wb, role, n_rows):
    ws = wb.active; ws.title = "Petunjuk"; ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 3; ws.column_dimensions["B"].width = 100; ws.column_dimensions["C"].width = 30
    for i, (kind, t) in enumerate(instruction_lines(role, n_rows), 3):
        c = ws.cell(i, 2); _put(c, t); c.alignment = B.WRAP
        c.font = {"title": _f(size=16, bold=True, color=B.NAVY), "sub": _f(color=B.GREY), "warn": _f(bold=True, color=B.RED), "head": _f(bold=True, color=B.NAVY), "text": _f()}[kind]
        if kind in ("text", "warn"): ws.row_dimensions[i].height = max(18, 15 * (-(-len(t) // 100)) + 6)
    r1, r2 = consent_rows(role)
    ws.cell(r1, 2, "Saya sudah membaca petunjuk dan peringatan isi, berusia dewasa, dan setuju ikut serta secara sukarela.").alignment = B.WRAP
    ws.cell(r2, 2, "Apakah Anda ikut menilai pada putaran 1 studi ini? (Jawaban Anda dicatat apa adanya; jawab sesuai keadaan.)").alignment = B.WRAP
    for r, opts in ((r1, [CONSENT_YES, CONSENT_NO]), (r2, ["Ya", "Tidak"])):
        v = DataValidation(type="list", formula1='"' + ",".join(opts) + '"', allow_blank=True, errorStyle="stop", showErrorMessage=True,
                           errorTitle="Pilih dari daftar", error="Pilih salah satu dari dropdown."); ws.add_data_validation(v)
        c = ws.cell(r, 3); c.fill = B.fill("FFF2CC"); c.border = B.BOX; c.alignment = B.CENTER; c.protection = Protection(locked=False); v.add(c)
        ws.cell(r, 2).font = _f(bold=True)
    ws.protection.sheet = True


def read_sheet(path, sheet):
    """-> ({token: (text, answer)}, consent, prior participation)."""
    wb = load_workbook(path); ws = wb[sheet]; rows = {}
    ac = next(c for c in range(1, ws.max_column + 1) if ws.cell(HDR, c).value == "Jawaban"); tc = next(c for c in range(1, ws.max_column + 1) if ws.cell(HDR, c).value == "token")
    for r in range(FIRST, ws.max_row + 1):
        t = ws.cell(r, tc).value
        if t: rows[t] = (ws.cell(r, 2).value, ws.cell(r, ac).value)
    role = {v: k for k, v in SHEET.items()}[sheet]; r1, r2 = consent_rows(role); pw = wb["Petunjuk"]
    return rows, pw.cell(r1, 3).value, pw.cell(r2, 3).value


# ------------------------------------------------------------------ gates and records
def check_frozen(protocol=PROTOCOL2, pins=None, frame=None, rows=None):
    if not os.path.exists(protocol) or not re.search(r"^Status: \*\*FROZEN", open(protocol, encoding="utf-8").read(), re.M): raise SystemExit(f"{protocol} is not FROZEN")
    for p, h in (PINS2 if pins is None else pins).items():
        if sha1(p) != h: raise SystemExit(f"{p} does not have the SHA-1 written in the protocol")
    if frame and rows is not None and len(_load(frame)) != rows: raise SystemExit(f"frame must have {rows} rows")


def record_path(attempt, rec=R2): return f"{rec}/calibration_attempt{attempt}.json"


def load_record(attempt, rec=R2):
    p = record_path(attempt, rec); return json.load(open(p)) if os.path.exists(p) else None


def calibration_passed(rec=R2): return any((load_record(a, rec) or {}).get("passed") for a in (1, 2))


def _secret(priv):
    os.makedirs(priv, exist_ok=True); sp = f"{priv}/secret.txt"
    if not os.path.exists(sp): open(sp, "w").write(secrets.token_hex(16))
    return open(sp).read().strip()


def _order(rows, secret, kind, rater): return sorted(rows, key=lambda r: hashlib.sha1(f"{secret}|{kind}{rater}|{r['token']}".encode()).hexdigest())


# ------------------------------------------------------------------ calibration
def calibration_build(attempt, mat=MAT, priv=PRIV, rec=R2, cal_items=None, gates=True, protocol=PROTOCOL2, force=False):
    if attempt not in (1, 2): raise SystemExit("calibration attempts are 1 and 2; there is no third one")
    if gates: check_frozen(protocol)
    if calibration_passed(rec): raise SystemExit("calibration has already passed")
    if load_record(attempt, rec) and not force: raise SystemExit(f"calibration attempt {attempt} was already checked")
    if attempt == 2 and not (load_record(1, rec) and load_record(1, rec)["passed"] is False): raise SystemExit("calibration 2 is allowed only after calibration 1 has failed")
    os.makedirs(mat, exist_ok=True); targets = [f"{mat}/calibration{attempt}_rater{r}.xlsx" for r in (1, 2)]
    if not force and any(os.path.exists(t) for t in targets): raise SystemExit("calibration workbooks exist; use --force only before anyone has started")
    secret = _secret(priv); items = _load((cal_items or CAL_ITEMS)[attempt])
    rows = [{"post_id": i["post_id"], "stratum": i["stratum"], "text": i["text"], "token": token(secret, f"cal{attempt}", i["post_id"])} for i in items]
    orders = {}
    for rater, path in zip((1, 2), targets):
        orders[rater] = _order(rows, secret, f"calorder{attempt}_", rater); wb = _new_wb(); _petunjuk(wb, "calibration", len(rows))
        _grid(wb, "Kalibrasi: pilih jawaban di kolom kuning", orders[rater], name="Kalibrasi"); wb.save(path)
    pos = {rt: {r["token"]: i + 1 for i, r in enumerate(orders[rt])} for rt in (1, 2)}
    with open(f"{priv}/calibration{attempt}_key.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["token", "post_id", "stratum", "position_rater1", "position_rater2"])
        for r in rows: w.writerow([r["token"], r["post_id"], r["stratum"], pos[1][r["token"]], pos[2][r["token"]]])
    return len(rows)


def _checked(path, sheet, who):
    rows, consent, prior = read_sheet(path, sheet)
    if consent != CONSENT_YES: raise SystemExit(f"{who}: the consent box is not ticked")
    if prior not in ("Ya", "Tidak"): raise SystemExit(f"{who}: the question whether this person took part in round 1 is not answered")   # D7: "Ya" is allowed and recorded
    return rows, _answers(rows, who), prior


def calibration_check(attempt, rater1, rater2, rec=R2, mat=MAT):
    import analyze_r2_replication as A
    if attempt not in (1, 2): raise SystemExit("calibration attempts are 1 and 2")
    if load_record(attempt, rec): raise SystemExit(f"calibration attempt {attempt} was already checked")
    r1, a1, p1 = _checked(rater1, "Kalibrasi", "rater 1"); r2, a2, p2 = _checked(rater2, "Kalibrasi", "rater 2")
    if set(r1) != set(r2): raise SystemExit("the two calibration workbooks do not hold the same rows")
    cat = {YES: "yes", NO: "no", UNSURE: "unsure"}; toks = sorted(r1)
    m = A.agreement([cat[a1[t]] for t in toks], [cat[a2[t]] for t in toks])
    passed = bool(m["percent_agreement"] >= CAL_MIN_AGREEMENT and m["gwet_ac1"] is not None and m["gwet_ac1"] >= CAL_MIN_AC1)
    out = {"attempt": attempt, "n": len(toks), "percent_agreement": m["percent_agreement"], "gwet_ac1": m["gwet_ac1"], "cohen_kappa": m["cohen_kappa"],
           "thresholds": {"percent_agreement": CAL_MIN_AGREEMENT, "gwet_ac1": CAL_MIN_AC1}, "passed": passed,
           "workbook_sha1": {"rater1": sha1(rater1), "rater2": sha1(rater2)}, "prior_participation_round1": {"rater1": p1, "rater2": p2}, "differing_rows": sum(a1[t] != a2[t] for t in toks),
           "next": "continue to the main rating (build)" if passed else ("one more calibration (attempt 2, other 30 posts)" if attempt == 1 else "STOP: calibration failed twice; stop and report")}
    os.makedirs(rec, exist_ok=True); json.dump(out, open(record_path(attempt, rec), "w"), indent=1)
    os.makedirs(mat, exist_ok=True)
    with open(f"{mat}/calibration{attempt}_differences.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["text", "rater1", "rater2"])
        for t in toks:
            if a1[t] != a2[t]: w.writerow([r1[t][0], a1[t], a2[t]])
    return out


# ------------------------------------------------------------------ main rating
def build(mat=MAT, priv=PRIV, rec=R2, items=ITEMS2, frame=FRAME2, partb=B.PARTB_ITEMS, force=False, gates=True, protocol=PROTOCOL2):
    if gates: check_frozen(protocol, frame=frame, rows=EXPECTED_ROWS2)
    if not calibration_passed(rec): raise SystemExit("calibration has not passed: no round 2 workbook is made")        # not bypassable: gates=False skips only the protocol and pin checks
    os.makedirs(mat, exist_ok=True); targets = [f"{mat}/rater{r}.xlsx" for r in (1, 2)]
    if not force and any(os.path.exists(t) for t in targets): raise SystemExit("workbooks exist; they may hold answers. Use --force only before anyone has started.")
    secret = _secret(priv); rows = B.build_rows(items, frame, partb)
    for r in rows: r["token"] = token(secret, "row2", r["item_id"])
    orders = {}
    for rater, path in zip((1, 2), targets):
        orders[rater] = _order(rows, secret, "order2_", rater); wb = _new_wb(); _petunjuk(wb, "rater", len(rows))
        _grid(wb, "Penilaian: pilih jawaban di kolom kuning", orders[rater]); wb.save(path)
    pos = {rt: {r["token"]: i + 1 for i, r in enumerate(orders[rt])} for rt in (1, 2)}
    with open(f"{priv}/key.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["token", "item_id", "post_id", "part", "stratum", "position_rater1", "position_rater2"])
        for r in rows: w.writerow([r["token"], r["item_id"], r["post_id"], r["part"], r["stratum"], pos[1][r["token"]], pos[2][r["token"]]])
    return len(rows)


def lock(rater1, rater2, lock_path=LOCK):
    r1, a1, _p1 = _checked(rater1, "Penilaian", "rater 1"); r2, a2, _p2 = _checked(rater2, "Penilaian", "rater 2")
    if set(r1) != set(r2): raise SystemExit("the two rater workbooks do not hold the same rows")
    rec = {"rows": len(r1), "workbook_sha1": {"rater1": sha1(rater1), "rater2": sha1(rater2)}}
    if os.path.exists(lock_path) and json.load(open(lock_path)) != rec: raise SystemExit("the workbooks were locked before with other content")
    os.makedirs(os.path.dirname(lock_path), exist_ok=True); json.dump(rec, open(lock_path, "w"), indent=1); return rec


def _verify_lock(rater1, rater2, lock_path):
    if not os.path.exists(lock_path): raise SystemExit("the rater workbooks are not locked yet (run lock first)")
    L = json.load(open(lock_path))["workbook_sha1"]
    if sha1(rater1) != L["rater1"] or sha1(rater2) != L["rater2"]: raise SystemExit("a rater workbook changed after the lock")


def adjudicate(rater1, rater2, out=f"{MAT}/adjudicator.xlsx", secret_path=f"{PRIV}/secret.txt", lock_path=LOCK):
    _verify_lock(rater1, rater2, lock_path); secret = open(secret_path).read().strip()
    r1, a1, _p1 = _checked(rater1, "Penilaian", "rater 1"); r2, a2, _p2 = _checked(rater2, "Penilaian", "rater 2")
    if set(r1) != set(r2) or any(r1[t][0] != r2[t][0] for t in r1): raise SystemExit("the two rater workbooks do not hold the same rows and texts")
    todo = [t for t in r1 if needs_decision(a1[t], a2[t])]; rows = []
    for t in sorted(todo, key=lambda t: hashlib.sha1(f"{secret}|adjorder2|{t}".encode()).hexdigest()):
        pair = [a1[t], a2[t]]
        if int(hashlib.sha1(f"{secret}|adjswap2|{t}".encode()).hexdigest(), 16) % 2: pair.reverse()
        rows.append({"text": r1[t][0], "token": t, "vals": pair})
    wb = _new_wb(); _petunjuk(wb, "adjudicator", len(rows)); _grid(wb, "Keputusan: pilih jawaban di kolom kuning", rows, extra_cols=("Jawaban 1", "Jawaban 2"), name="Keputusan")
    os.makedirs(os.path.dirname(out), exist_ok=True); wb.save(out)
    return {"rows_total": len(r1), "rows_for_adjudication": len(rows)}


def export(rater1, rater2, adjudicator, out=f"{R2}/ratings_final_round2.csv", key=f"{PRIV}/key.csv", lock_path=LOCK, participation=None):
    _verify_lock(rater1, rater2, lock_path)
    r1, a1, p1 = _checked(rater1, "Penilaian", "rater 1"); r2, a2, p2 = _checked(rater2, "Penilaian", "rater 2")
    ra, ca, pa = read_sheet(adjudicator, "Keputusan")
    if ca != CONSENT_YES: raise SystemExit("adjudicator: the consent box is not ticked")
    if pa not in ("Ya", "Tidak"): raise SystemExit("adjudicator: the question whether this person took part in round 1 is not answered")   # D7: "Ya" is allowed and recorded
    K = {r["token"]: r for r in csv.DictReader(open(key, encoding="utf-8"))}
    if set(r1) != set(K) or set(r2) != set(K): raise SystemExit("rater workbooks and key do not hold the same rows")
    need = {t for t in K if needs_decision(a1[t], a2[t])}
    if set(ra) != need: raise SystemExit(f"the adjudicator workbook must hold exactly the {len(need)} rows that need a decision (it holds {len(ra)}, {len(set(ra) ^ need)} differ)")
    adj = _answers(ra, "adjudicator")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["post_id", "rater1", "rater2", "adjudicator"])
        for t in sorted(K, key=lambda t: K[t]["post_id"]): w.writerow([K[t]["post_id"], a1[t], a2[t], adj.get(t, "")])
    json.dump({"prior_participation_round1": {"rater1": p1, "rater2": p2, "adjudicator": pa}, "consent_ticked": 3, "workbooks_locked": True},
              open(participation or os.path.splitext(out)[0] + "_participation.json", "w"), indent=1)
    return {"rows": len(K), "rows_adjudicated": len(need), "agreement_rows": len(K) - len(need)}


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("calibration-build"); c.add_argument("--attempt", type=int, required=True, choices=(1, 2))
    k = sp.add_parser("calibration-check"); k.add_argument("--attempt", type=int, required=True, choices=(1, 2)); k.add_argument("--rater1", required=True); k.add_argument("--rater2", required=True)
    b = sp.add_parser("build"); b.add_argument("--force", action="store_true")
    l = sp.add_parser("lock"); l.add_argument("--rater1", required=True); l.add_argument("--rater2", required=True)
    a = sp.add_parser("adjudicate"); a.add_argument("--rater1", required=True); a.add_argument("--rater2", required=True); a.add_argument("--out", default=f"{MAT}/adjudicator.xlsx")
    e = sp.add_parser("export"); e.add_argument("--rater1", required=True); e.add_argument("--rater2", required=True); e.add_argument("--adjudicator", required=True)
    e.add_argument("--out", default=f"{R2}/ratings_final_round2.csv")
    x = ap.parse_args()
    if x.cmd == "calibration-build": print(json.dumps({"rows_per_rater": calibration_build(x.attempt)}))
    elif x.cmd == "calibration-check": print(json.dumps(calibration_check(x.attempt, x.rater1, x.rater2), indent=1))
    elif x.cmd == "build": print(json.dumps({"rows_per_rater": build(force=x.force)}))
    elif x.cmd == "lock": print(json.dumps(lock(x.rater1, x.rater2)))
    elif x.cmd == "adjudicate": print(json.dumps(adjudicate(x.rater1, x.rater2, x.out)))
    else: print(json.dumps(export(x.rater1, x.rater2, x.adjudicator, x.out)))


if __name__ == "__main__":
    main()
