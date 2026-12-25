#!/bin/bash
# Buat arsip anonim untuk reviewer dari commit terakhir. Tidak mengubah repo.
#   bash make_anon_archive.sh <folder_repo> <keluaran.zip>
set -e
REPO=$(cd "$1" && pwd); OUT=$(cd "$(dirname "$2")" && pwd)/$(basename "$2"); T=$(mktemp -d); D="$T/archive"; mkdir "$D"
git -C "$REPO" archive HEAD | tar -x -C "$D"                 # tanpa .git, jadi riwayat commit tidak ikut
cd "$D"
rm -rf backup_* adjudication_open results/human_eval_e1cf private fig \
       paper/JSC_* paper/ACI_* paper_private paper/revisi_* logs make_anon_archive.sh paper/README.md CORRECTIONS_* results/audited/CORRECTIONS_*                        # naskah lama, foto penulis, cadangan, bahan anotasi yang belum selesai
python3 - <<'P'
# bersihkan metadata Excel (pembuat, penyunting terakhir, alamat folder) dan nama penulis di README; isi sel tidak diubah
import os, re, zipfile
for r, _, fs in os.walk('.'):
    for f in fs:
        p = os.path.join(r, f)
        if p.endswith('.xlsx'):
            z = zipfile.ZipFile(p); parts = [(i, z.read(i.filename)) for i in z.infolist()]; z.close()
            with zipfile.ZipFile(p, 'w', zipfile.ZIP_DEFLATED) as w:
                for i, d in parts:
                    if i.filename == 'docProps/core.xml':
                        d = re.sub(rb'(<(dc:creator|cp:lastModifiedBy)[^>]*>)[^<]*(</)', rb'\1\3', d)
                    if i.filename == 'xl/workbook.xml':
                        d = re.sub(rb'<mc:AlternateContent.*?</mc:AlternateContent>', b'', d, flags=re.S)
                    w.writestr(i.filename, d)
        elif p.endswith('README.md'):
            t = open(p, encoding='utf-8').read(); u = re.sub(r'Firdaus', 'Author', t)
            if u != t: open(p, 'w', encoding='utf-8').write(u)
P
# nama jurnal dan riwayat pengiriman tidak ikut ke reviewer; isi data, protokol dan hasil tidak diubah
mv paper/aci_tables paper/supplement_tables; mv tests/test_jsc_v3_reproducibility.py tests/test_v3_reproducibility.py
python3 - <<'P'
import os, re
for r, _, fs in os.walk('.'):
    for f in fs:
        p = os.path.join(r, f)
        if not (p.endswith(('.py', '.sh')) or f in ('README.md', 'reproducibility_notes.md', '.gitignore')): continue
        t = open(p, encoding='utf-8').read(); u = t.replace('aci_tables', 'supplement_tables').replace('test_jsc_v3', 'test_v3')
        u = '\n'.join(l for l in u.split('\n') if 'CORRECTIONS_ACI' not in l)
        u = re.sub(r'\bJSC(?=[ _])', 'manuscript', u)
        if u != t: open(p, 'w', encoding='utf-8').write(u)
P
NAMES='JSC|Journal of Social Computing|CORRECTIONS_ACI|RESPON_AUDIT|firdaus|hilman|sarasjati|marutho|ilham|unimus|19182630014|/Users/[A-Za-z]'
python3 - "$NAMES" <<'P'
import os, re, sys, zipfile
rx = re.compile(sys.argv[1].encode(), re.I); bad = []
for r, _, fs in os.walk('.'):
    for f in fs:
        p = os.path.join(r, f); data = open(p, 'rb').read()
        blobs = [data]
        if p.endswith(('.xlsx', '.docx')):
            z = zipfile.ZipFile(p); blobs = [z.read(n) for n in z.namelist()]
        hit = {m.group(0).decode(errors='replace') for b in blobs for m in rx.finditer(b)}
        if hit: bad.append((p, sorted(hit)[:4]))
print('\n'.join(f'MASIH ADA IDENTITAS: {p} {h}' for p, h in bad) or 'Pemindaian identitas: bersih'); sys.exit(bool(bad))
P
rm -f "$OUT"; zip -qr "$OUT" . ; echo "Arsip: $OUT ($(du -h "$OUT" | cut -f1))"; rm -rf "$T"
