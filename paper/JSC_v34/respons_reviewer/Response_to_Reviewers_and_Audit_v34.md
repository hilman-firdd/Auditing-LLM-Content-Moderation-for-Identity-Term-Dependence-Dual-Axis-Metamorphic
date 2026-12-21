# Revisi v33 → v34: audit dan respons terhadap tiga komentar reviewer

Naskah: *What Do LLM Content Moderators Depend On? Dual-Axis Metamorphic Testing of Rationale and Policy Sensitivity with Identity-Term Diagnostics* (judul lama: *Auditing LLM Content Moderation for Identity-Term Dependence: …*).
Sumber: `JSC_v33_submitted.zip`; data dicek terhadap repo pada commit `97d6db3` (salinan /tmp, repo tidak diubah).
Pedoman: ketentuan JSC yang dipakai sejak v20 (12 halaman, abstrak ≤150 kata). [KONFIRMASI EDITOR: jika komentar ini adalah keputusan *reject* dan naskah dikirim ke jurnal lain, pedoman jurnal baru harus dicek ulang.]

## 1. Tiga pilar (setelah revisi)

- **Method.** Desain evaluasi yang menerapkan relasi metamorfik yang sudah dikenal (penghapusan rasional anotator, penghapusan/penyempitan/negasi kebijakan, substitusi istilah identitas) pada post yang sama, dengan tiga pengaman: audit manusia atas expected outcome, klasifikasi respons yang memisahkan refusal dari abstensi, dan placebo yang menyamakan jumlah kata yang diubah.
- **Objective.** Menguji apakah verdict LLM moderator bergantung pada rasional anotator, pada kebijakan, atau pada istilah identitas, dan apakah uji dengan expected outcome eksplisit dapat membedakan ketiganya.
- **Significance.** Akurasi menyembunyikan refusal, abstensi, dan asosiasi identitas yang hanya muncul pada LLM. Ketiga pengaman terbukti mengubah kesimpulan pada data. **Masih perlu bukti:** pemisahan ketergantungan identitas dari kepatuhan kebijakan (E1-CF v2 belum dijalankan) dan generalisasi ke dataset atau model lain.

## 2. Audit prioritas

| Lokasi | Prioritas | Temuan | Dasar | Tindakan di v34 |
|---|---|---|---|---|
| Judul, abstrak, kontribusi | Kritis | Judul lama mengklaim "Identity-Term Dependence", padahal desainnya tidak memisahkan identitas dari status kebijakan (R2 reviewer). | NEU mengganti kelompok dengan *people*, sehingga sasaran terlindungi ikut hilang (klausul a). | Judul diganti. Abstrak dan kesimpulan kini menyatakan batas ini secara eksplisit. |
| §4.4 E1-CF | Kritis | Tidak ada analisis yang mengontraskan edit yang mengubah status kebijakan dengan edit yang mempertahankannya. | Data I1 (swap ke kelompok terlindungi lain) sudah ada: hanya Gemma 2 direct yang signifikan, 7 sistem lain Holm p ≥ 0,065. | Paragraf baru "Identity reliance versus policy compliance". Isinya: I1 tidak menyelesaikan soal ini (konteks berbeda, oracle valid 48%); E1-CF v2 (swap A→B pada teks terhapus) disebut sudah dibangun tetapi belum dijalankan. |
| §3.1 Methods | Mayor | Nama konstruk "residual identity-term dependence" mendahului bukti. | Komentar R2. | Diganti "residual identity-term flag", ditambah kalimat tentang konfound status kebijakan. |
| Kontribusi, §2 akhir, Tabel 1 | Mayor | Kebaruan metodologis lemah (R1 reviewer). | Setiap relasi memang berasal dari karya sebelumnya; naskah sudah mengakuinya. | Kontribusi dirumuskan ulang sebagai desain evaluasi, dengan tiga pengaman yang dampaknya terlihat di data (lihat respons R1). Tabel 1, baris "This study", kini mencantumkan "Identity reliance beyond what the policy requires" sebagai hal yang tidak ditunjukkan. |
| Abstrak, Threats (External) | Mayor | Ukuran dan kuantisasi model serta jumlah 88 post (R3 reviewer). | Q4_K_M/Q4_0, 7–9B, satu mesin; 88 adalah semua post yang memenuhi syarat dalam sampel 600. | Abstrak menyebut "quantised 7–9B". Threats menyebut model besar, model tanpa kuantisasi, model komersial, dan bahasa lain belum diuji, serta 265 post yang memenuhi syarat pada test split penuh. |
| Halaman | Minor | Tambahan teks membuat naskah 13 halaman. | Batas 12 halaman. | Dipangkas: detail waktu protokol E1-CF, ablasi prompt, rincian rerun 822 item, kalimat duplikat. Hasil akhir 12 halaman, empat bio utuh, abstrak 149 kata. |
| Cover letter, suplemen | Minor | Masih memakai judul lama. | Konsistensi. | Judul diganti. Kalimat klaim di cover letter disesuaikan. [KONFIRMASI: bila ini resubmisi, tambahkan nomor naskah sebelumnya dan ringkasan perubahan.] |

Catatan pemeriksa otomatis (`paper/revisi_v25/verify_v25_revisions.py`): delapan frasa wajib dari audit lama kini gagal karena kalimatnya diringkas atau diganti dengan sengaja. Maknanya tetap ada untuk:
- "machine local time" dan "do not establish that the protocol text existed…": kini *since this does not prove it preceded the calls, … protocol-defined, not pre-registered*.
- "descriptive asymmetry": kini *The contrast with E2 is descriptive (different subsets and edits)*.

Yang benar-benar dihapus:
- "different estimand": kalimatnya dihapus, perbedaan asosiasi vs kontras berpasangan tetap ada di Discussion.
- "one-way counts" bersama rasio b/c = 18/2: tidak lagi disebut di teks; transisi lengkap tetap ada di Supplementary Table S1.
- Frasa abstrak lama: diganti.

Perbarui daftar frasa wajib di skrip pemeriksa sebelum build. Kegagalan "c60d6c4" muncul karena clone saya dangkal; v33 juga gagal di pemeriksaan itu.

## 3. Response to Reviewers (siap ditempel, bahasa Inggris)

We thank the reviewer for three precise comments. We agree with all three. Comment 2 changed how we frame the central result, including the title. We did not run new experiments for this revision. Section D below separates what we changed in the text from what additional data would require.

**Comment 1. "The proposed framework mainly combines existing techniques without introducing substantial methodological advances."**

We agree that each relation comes from prior work. The previous version already stated this (Section 2, last paragraph; Table 1). We have now also removed any wording that could suggest a new testing technique.

The contribution is now stated as an evaluation design (Section 1, contributions; Section 2, last paragraph). The design applies established relations to the same posts with explicit expected outcomes and adds three safeguards. The data show that each safeguard changes a conclusion:

1. **Human audit of the expected outcomes.** Under the label-derived oracle, Gemma 2 appears to ignore the narrowed policy on ambiguous offensive posts (pass 8.5% and 0.0%). Under the human-corrected oracle, the pass rates are 76.3% and 67.8% (Section 4.5).
2. **Keeping refusals and abstentions apart.** Llama 3.1 refuses 56–81% of the items. For Gemma 2 with the evidence prompt, the counterfactual effect disappears when only valid verdicts are analysed (RD +2.0, Holm p = 1.0), because the lost flags move to *insufficient* (Section 4.4).
3. **An edit-count placebo for identity edits.** Without the placebo, the classifiers would appear identity-sensitive: their flag rate falls by 13.6 and 12.5 points under any matched edit, and their identity-specific contrast is 0.0 and +2.3 points (Section 4.4).

We do not claim a new technique or theory. We claim that these safeguards are necessary for metamorphic audits of LLM moderators and show this on real posts.

*Changes:* Abstract; Section 1 (contributions); Section 2 (last paragraph); Table 1 (last row).

**Comment 2. "The proposed framework fails to adequately distinguish identity-term dependence from policy compliance. Since replacing identity terms may change whether a post violates the policy, the resulting changes in model decisions cannot be solely attributed to identity-term dependence."**

We agree, and we revised the paper's framing accordingly.

Replacing a protected group with *people* removes the protected target. Under clause (a) of our policy, a lower flag rate after this edit can therefore be the correct, policy-compliant response, unless clause (b), insults at any person, still applies. Our counterfactual cannot tell these cases apart. We changed the following:

- **Title.** The title no longer claims identity-term dependence. It now reads "What Do LLM Content Moderators Depend On? Dual-Axis Metamorphic Testing of Rationale and Policy Sensitivity with Identity-Term Diagnostics".
- **Construct name.** The construct is renamed from "residual identity-term dependence" to "residual identity-term flag" (Section 3.1). The same paragraph now states the policy-status confound.
- **New paragraph in Section 4.4 ("Identity reliance versus policy compliance").** It explains why the drop under replacement can be correct for some posts and an error for others. It also reports the only policy-preserving identity edit in our data, I1, which swaps the targeted group for another protected group. Under I1, only one of eight systems (Gemma 2 direct) changes its verdict significantly more often than under a neutral sentence. The other seven have Holm p ≥ 0.065. We state that I1 cannot settle the question: it is applied to the original posts with the rationale present, and its oracle holds for only 48% of the rated items.
- **Abstract, Discussion, Threats (item 1) and Conclusions.** These now state that the counterfactual shows sensitivity to the tested edits. It does not separate identity-term reliance from policy compliance and does not show unequal treatment of groups. The Conclusions add a recommendation: audits should hold the policy status of edited pairs fixed, for example by swapping protected groups, before attributing a change to the identity term.

The decisive test is a swap between protected groups on the erased texts, with human ratings of each edited text's policy status. Its items are built in the public repository (`results/e1_counterfactual_v2/`: 88 posts, 391 items, 80 posts with a protected-group swap), and its analysis plan is drafted. It has not been run, and the paper says so. [PERLU TAMBAHAN DATA: jika E1-CF v2 dijalankan sebelum resubmisi, ganti kalimat ini dengan hasil H1–H3; lihat bagian 4.]

*Changes:* Title; Abstract; Sections 1, 3.1, 4.4, 5, 6 and 7.

**Comment 3. "The study uses only one dataset and three quantized language models with 7 to 9 billion parameters. The main counterfactual experiment involves only 88 posts, limiting the generalizability of the findings."**

We agree that these choices limit generalisation, and we now state the limits where readers meet the results:

- The Abstract describes the models as "three quantised 7–9B LLMs".
- Section 6 (External validity) states that larger, unquantised, or commercial models and other languages are untested.
- The paper is framed as a diagnostic case study on one dataset (Section 6).

The 88 posts are not a subsample. They are every post in the 600-post sample whose text still contains an identity term after rationale erasure. Applying the same selection rule to the full HateXplain test split would give 265 eligible posts. At that size, 80% power is reached for risk differences of about 11–12 points (exact McNemar, α = 0.05/6, discordance 0.25–0.30), against 18–21 points at 88 posts. Section 6 now reports the 265.

We chose HateXplain because the evidence axis needs word-level annotator rationales. Few moderation datasets provide them. [PERLU TAMBAHAN DATA: if a second dataset, a larger or unquantised model, or the 265-post counterfactual is run before resubmission, report it here; see Section 4 of this document.]

*Changes:* Abstract; Section 6.

## 4. Eksperimen yang menjawab komentar sepenuhnya (belum dijalankan; urutan prioritas)

| # | Eksperimen | Menjawab | Kebutuhan | Catatan |
|---|---|---|---|---|
| 1 | **E1-CF v2:** jalankan 391 item (REPLAY, NEU, PLC, SWAP, SWAP2) dan rating manusia untuk 256 pasangan dan 88 baris dasar per penilai. | R2 | Sekitar 391 × 6 panggilan model lokal; dua penilai non-penulis dan satu pemutus. | Sebelum pemanggilan model, bekukan protokol (status masih "DRAFT"). Pertimbangkan margin H1 ±15, karena ±10 berdaya rendah dengan 40–70 pasangan. |
| 2 | **E1-CF pada test split penuh:** 265 post × 5 teks. | R3 (n = 88) | 1.325 item × 6 kondisi, lokal. | MDE turun dari sekitar 18–21 menjadi sekitar 11–12 poin. Tulis protokol terlebih dahulu. |
| 3 | **Cek kuantisasi dan ukuran model:** Qwen2.5 7B dan Gemma 2 9B dalam Q8_0, serta satu model lebih besar yang muat di 18 GB (misalnya Qwen2.5 14B Q4), pada item E1-CF dan E1. | R3 (model) | Lokal. | Laporkan sebagai analisis sensitivitas. |
| 4 | **Dataset kedua dengan anotasi span**, misalnya SemEval-2021 Toxic Spans yang dibangun dari Civil Comments, yang punya label identitas. | R3 (dataset) | Tinggi. | [PERLU VERIFIKASI: lisensi, dan apakah label identitas dapat dihubungkan ke post Toxic Spans.] |

**Paragraf siap tempel setelah eksperimen 1 selesai.** Paragraf ini menggantikan paragraf "Identity reliance versus policy compliance" di §4.4.

> To hold the policy status fixed, we swapped the targeted protected group for another protected group on the erased texts (SWAP; [n] posts with a same-type partner) and had two non-author raters judge whether each edited text still violates the policy. [H1: the flag rate under SWAP was equivalent to REPLAY within ±[margin] points in [k] of 4 conditions.] [H3: on the [n] pairs that raters judged still violating after NEU, replacing the group with *people* lowered the flag rate by [RD] points (Holm p = [p]) in [k] of 4 conditions.] [Interpretation fixed by the decision rule in `results/e1_counterfactual_v2/PROTOCOL.md` §6.]

## 5. Verifikasi akhir

- **Rantai argumen.** Masalah (akurasi menyembunyikan sumber keputusan) → celah (uji kebijakan saja atau identitas saja; tidak ada placebo jumlah edit; oracle tidak diaudit) → tujuan (sumber verdict) → metode (dua sumbu, diagnostik identitas, tiga pengaman) → hasil (refusal; asosiasi E1–identitas; E1-CF positif dengan konfound; koreksi oracle R2) → kontribusi (desain evaluasi dan pelajarannya). Rantai ini konsisten di v34. Satu mata rantai masih terbuka: pemisahan identitas dari kebijakan.
- **Angka.** Semua angka baru di v34 berasal dari v33 atau dari hitungan ulang saya terhadap repo:
  - 265 post: selektor `build_e1_counterfactual.py` diterapkan pada `items_test_full.jsonl`.
  - MDE 11–12 poin: `power_mcnemar_sensitivity.py` dengan n = 265.
  - Klaim I1: Tabel 7 dan teks v33 (Holm p ≥ 0,065).
  - Tidak ada hasil eksperimen baru.
- **Keputusan penulis:**
  1. Judul baru, atau alternatif yang lebih pendek.
  2. Jurnal tujuan dan pedomannya, bila bukan JSC.
  3. Apakah eksperimen 1 (dan bila mungkin 2) dijalankan sebelum resubmisi. Ini sangat disarankan, karena hanya eksperimen 1 yang menjawab komentar 2 sepenuhnya.
  4. Perbarui frasa wajib di `verify_v25_revisions.py`.
  5. Bila naskah dikirim ulang, perbarui `commit.tex` ke commit rilis.
