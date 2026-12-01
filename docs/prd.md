# Product Requirements Document (PRD) — TetoCommit: Parallel Git Commit Analyzer

## 1. Tujuan, Konteks Akademik, & Pertanyaan Riset

### 1.1 Konteks Penugasan Resmi (RPS `FM-FKT-20-01`, Rev. 0, Tgl. Eff. 06 Feb 2026)
- **Nama Tugas:** Proyek / Simulasi Pemrosesan Data Terdistribusi dan Visualisasi Metrik Performa.
- **Sifat & Jenis:** Proyek sumatif kelompok (7 anggota), periode minggu 1–15, batas waktu pertemuan ke-14, penilai: Dosen.
- **Bobot Nilai:** 50% dari total nilai akhir mata kuliah (100%).
- **Aturan Evaluasi:**
  1. Setiap mahasiswa wajib meraih nilai minimal **60** (skala 100) untuk nilai akhir keseluruhan proyek; jika di bawah 60, wajib memperbaiki tugas proyek.
  2. Jika mahasiswa tidak mengerjakan keseluruhan proyek, nilai proyek dinyatakan **0** (tidak lulus penugasan proyek).
- **Ruang Lingkup & Luaran RPS:** Mensimulasikan sistem terdistribusi sederhana (*multiprocessing* atau simulasi cluster virtual) untuk memecah beban kerja ke beberapa *worker* virtual, mengukur serta memvisualisasikan metrik kinerja (waktu eksekusi, penggunaan CPU/memori, *throughput*), dan mempresentasikan hasilnya.

### 1.2 Tujuan Produk
**TetoCommit** adalah aplikasi Python + Dash yang dijalankan secara lokal pada sistem operasi **Windows** untuk:
1. Mengekstrak riwayat commit dari repositori Git lokal dan merangkum aktivitas repositori (kontribusi per *author*, aktivitas harian, serta analisis pesan commit).
2. Mendistribusikan beban pemrosesan ke beberapa proses pekerja (*virtual workers*) melalui `multiprocessing`, memverifikasi kesetaraan keluaran terhadap pemrosesan sekuensial (`paralel == sequential`), serta memvisualisasikan perbandingan metrik kinerja.

### 1.3 Pertanyaan Riset (Eksperimen Sistem Terdistribusi)
1. **RQ-01 (Skalabilitas Worker):** Bagaimana pengaruh variasi jumlah *worker* (`sequential`, `1`, `2`, dan `4` proses) terhadap *execution time*, *throughput* (commit/detik), *speedup*, dan *efficiency* pada pemrosesan riwayat commit Git?
2. **RQ-02 (Overhead vs Beban Kerja):** Pada ukuran dataset dan beban analisis teks commit seperti apa pemrosesan paralel dengan metode `spawn` di Windows mulai mengungguli eksekusi sekuensial, serta seberapa besar pengaruh *spawn overhead*, serialisasi IPC (*pickling*), dan agregasi serial terhadap **Hukum Amdahl**?
3. **RQ-03 (Profil Sumber Daya):** Bagaimana penggunaan CPU dan memori (*RSS*) proses induk beserta proses anak (`psutil`) pada setiap konfigurasi jumlah *worker*?

---

## 2. Stakeholder & Pembagian Peran Tim (7 Anggota)

| Stakeholder | Peran / Kepentingan | Tanggung Jawab Utama & Kepemilikan Modul |
|---|---|---|
| **Dosen Penguji** | Penilai tugas sumatif (RPS `FM-FKT-20-01`) | Menilai implementasi paralel (25%), metrik kinerja (20%), visualisasi (20%), presentasi (20%), dan laporan (15%). |
| **Gilbert** | Koordinator & Integrator | Setup repo, `tetocommit/models.py`, kontrak antar-modul, integrasi akhir, `docs/architecture.md`. |
| **Louis** | Pemilik Modul Ekstraksi | `tetocommit/collector.py`, validasi path repo, ekstraksi Git CLI aman, `data/sample_commits.json`, `tests/test_collector.py`. |
| **Kindy** | Pemilik Modul Analisis & Agregasi | `tetocommit/analyzer.py`, hitung *author*/tanggal/kategori/kata, fungsi *merge* idempoten, `tests/test_analyzer.py`. |
| **Edbert** | Pemilik Modul Worker & Batching | `tetocommit/workers.py`, pembagian *batch*, coordinator `ProcessPoolExecutor`, pelacakan PID/durasi/error, `tests/test_workers.py`. |
| **Ethan** | Pemilik Modul Metrik & Eksperimen | `tetocommit/metrics.py`, `tetocommit/benchmark.py`, *sampling* CPU/RAM `psutil`, eksperimen 5 repetisi, `docs/experiment-results.md`. |
| **Jessica** | Pemilik Dashboard & Visualisasi | `app.py`, `tetocommit/charts.py`, 3 tampilan Dash (*Analysis*, *Workers*, *Benchmarks*), grafik perbandingan ramah buta warna. |
| **Jhonson** | Pemilik Verifikasi, Ekspor, Dokumentasi | `tetocommit/exporter.py`, uji integrasi (`paralel == sequential`), `README.md`, `docs/project-plan.md`, `docs/report.md`, skrip demo. |

---

## 3. Use Case Utama

| ID | Nama Use Case | Aktor | Alur Utama |
|---|---|---|---|
| **UC-01** | Analisis Repositori Lokal | Mahasiswa / Penguji | Pengguna memasukkan path repo Git lokal, memilih mode (`sequential` atau `1/2/4` worker) & `batch_size`, lalu melihat total commit, grafik *author*, timeline harian UTC, dan statistik pesan. |
| **UC-02** | Inspeksi Eksekusi Worker | Mahasiswa / Penguji | Pengguna membuka tampilan *Workers* untuk memeriksa jumlah *worker* terkonfigurasi, daftar PID proses pekerja, jumlah *batch* selesai, durasi eksekusi, dan error (jika ada). |
| **UC-03** | Benchmark Perbandingan Worker | Ethan / Penguji | Pengguna (melalui tampilan *Benchmarks* atau CLI `python -m tetocommit.benchmark`) menjalankan benchmark (`sequential`, `1`, `2`, `4` worker × 5 repetisi) pada korpus commit identik, lalu meninjau grafik perbandingan dan status *correctness*. |
| **UC-04** | Ekspor Hasil ke CSV | Mahasiswa / Penguji | Pengguna menekan tombol unduh CSV pada dashboard (atau mengambil output di `results/`) untuk menyimpan ringkasan analisis atau tabel benchmark yang aman dari *formula injection*. |
| **UC-05** | Penanganan Input Tidak Valid | Mahasiswa / Penguji | Pengguna memasukkan path kosong, bukan direktori, bukan repo Git, atau `batch_size` tidak valid; sistem menolak eksekusi dan menampilkan pesan error ramah tanpa crash. |

---

## 4. Scope & Non-Scope

### 4.1 In-Scope (Final sesuai Draft & RPS)
- Input berupa repositori Git lokal yang sudah di-clone di luar folder aplikasi, serta dataset sampel di `data/sample_commits.json`.
- Ekstraksi metadata commit melalui perintah Git CLI (`git log`) tanpa dependensi library ekstraktor pihak ketiga.
- Penyimpanan *in-memory* dan ekspor ke JSON/CSV (`results/`).
- Eksekusi sekuensial dan paralel (`1`, `2`, `4` *worker* proses Python via `multiprocessing` / `ProcessPoolExecutor`).
- Antarmuka web lokal **Dash + Plotly** dengan 3 tampilan (*Analysis*, *Workers*, *Benchmarks*); kode layout/callback tipis ditempatkan di `app.py` dan fungsi visualisasi di `tetocommit/charts.py` (`DEC-01`).
- Evaluasi waktu eksekusi, *throughput*, *speedup*, *efficiency*, CPU/memori (`psutil`), dan uji kesetaraan hasil (`paralel == sequential`).
- **Penambahan Disetujui Pengguna:** File `LICENSE` di root repositori (tambahan di luar daftar Struktur Repo Final).

### 4.2 Out-of-Scope (Dilarang Masuk Tanpa Persetujuan Eksplisit)
- Database PostgreSQL atau basis data eksternal lain.
- Layanan Docker / kontainerisasi multi-node.
- *Auto-clone* otomatis dari URL remote GitHub/GitLab.
- Pembuatan laporan PDF otomatis dari aplikasi.
- Penggunaan statistik jumlah commit atau label pesan sebagai penilaian kualitas/kinerja individu developer (statistik hanya mendeskripsikan aktivitas repositori).
- Penambahan jeda buatan (*artificial delay* seperti `time.sleep()`) untuk membuat paralel tampak lebih cepat.

---

## 5. Functional Requirements (`FR-01` – `FR-09`)

| ID | Nama | Prioritas (MoSCoW) | Deskripsi Requirement | Acceptance Criteria (Teruji Secara Objektif) | Modul & Pemilik |
|---|---|---|---|---|---|
| **FR-01** | Validasi Path Repositori & Parameter | **Must** | Sistem memvalidasi path lokal sebagai direktori valid dan repositori Git sebelum ekstraksi, serta memvalidasi `worker_count`, `batch_size`, dan `max_commits`. | - Path kosong, tidak ada, file biasa, bukan repo Git, atau traversal tidak sah mengembalikan error ramah tanpa stack trace.<br>- Kegagalan `git rev-parse` atau `dubious ownership` terdeteksi dan dilaporkan jelas.<br>- `worker_count` hanya menerima bilangan bulat `{1, 2, 4}` (rentang aman `1..8`); `batch_size` bilangan bulat `1..10000`. | `collector.py` (Louis), `app.py` (Jessica) |
| **FR-02** | Ekstraksi Riwayat Commit | **Must** | Mengekstrak commit pada branch `HEAD` (termasuk merge commit per `DEC-04`) menggunakan `git log` menjadi daftar `CommitRecord` (`sha`, `author`, `timestamp` ISO-8601 UTC, `date_utc`, `message` penuh `%B`). | - Jumlah record hasil ekstraksi tanpa batas `max_commits` sama persis dengan output `git rev-list --count HEAD`.<br>- Pesan multi-baris, tanda kutip, karakter UTF-8/emoji, dan pesan kosong ter-parse tanpa menggeser field.<br>- Email author tidak disimpan di `CommitRecord`. | `collector.py` (Louis) |
| **FR-03** | Analisis Aktivitas & Pesan Commit | **Must** | Menghitung `total_commits`, jumlah commit per `author`, jumlah per tanggal UTC (`YYYY-MM-DD`), klasifikasi prefix pesan (`feat`, `fix`, `docs`, `other`), serta frekuensi kata pada pesan lengkap (`%B`). | - `sum(by_author.values()) == total_commits` dan `sum(by_date.values()) == total_commits`.<br>- Prefix `feat:` / `feat(scope):` terklasifikasi `feat` (demikian `fix`, `docs`, sisanya `other`, *case-insensitive*).<br>- Tokenisasi kata (lowercase, regex alfanumerik, filter *stopwords* tetap) bersifat deterministik. | `analyzer.py` (Kindy) |
| **FR-04** | Pembagian Batch & Eksekusi Paralel | **Must** | Coordinator membagi daftar `CommitRecord` ke dalam *batch* berukuran `batch_size` yang saling lepas, mengeksekusi secara sekuensial atau via `ProcessPoolExecutor` (`1`, `2`, `4` worker), dan mencatat `WorkerResult` (`batch_id`, `worker_pid`, `elapsed_seconds`, `error`). | - Setiap `CommitRecord` masuk ke tepat satu `Task` (`sum(len(t.records)) == len(records)`).<br>- Mode paralel menghasilkan minimal 1 `worker_pid` berbeda dari PID proses induk; pada `>=4` batch dan pool 2/4 worker, pool worker mengeksekusi batch paralel.<br>- Pool dibuat dan ditutup per run oleh Coordinator (`workers.py`), aman terhadap `spawn` Windows. | `workers.py` (Edbert) |
| **FR-05** | Agregasi Idempoten & Kesetaraan Hasil | **Must** | Menggabungkan `PartialSummary` tiap batch ke `AnalysisSummary` akhir tanpa menghitung ulang `batch_id` yang sama, serta memverifikasi `paralel == sequential`. | - Memanggil fungsi penggabungan dua kali untuk `batch_id` yang sama tidak mengubah `AnalysisSummary`.<br>- Untuk repositori dan `batch_size` apa pun, `AnalysisSummary` dari 1, 2, dan 4 worker identik (`==`) dengan mode sekuensial pada seluruh field. | `analyzer.py` (Kindy), `workers.py` (Edbert), `exporter.py` (Jhonson) |
| **FR-06** | Pengukuran Metrik Kinerja & Resource | **Must** | Mengukur waktu eksekusi pemrosesan (memisahkan waktu ekstraksi Git), *throughput* (`total_commits / elapsed_seconds`), *speedup* (`T_seq / T_parallel`), *efficiency* (`speedup / workers`), dan *sampling* CPU (%) serta memori RSS (MB) proses induk + anak via `psutil`. | - Waktu ekstraksi dicatat terpisah dari `elapsed_seconds` pemrosesan.<br>- *Process spawn*, distribusi *batch*, dan agregasi masuk dalam `elapsed_seconds` pemrosesan.<br>- Sampel `psutil` mencatat rata-rata dan puncak CPU (%) serta memori RSS (MB) proses induk dan proses anak. | `metrics.py` (Ethan) |
| **FR-07** | Benchmark Runner (5 Repetisi) | **Must** | Menjalankan perbandingan terkontrol antara `sequential` serta `1`, `2`, `4` worker menggunakan korpus `CommitRecord` yang sama sebanyak 5 repetisi per konfigurasi, menghitung median & variabilitas, serta menyimpan hasil ke CSV. | - Setiap eksekusi menghasilkan `4 × 5 = 20` baris `BenchmarkResult`.<br>- Seluruh 20 run memverifikasi `matches_sequential == True`.<br>- Tersedia *entry point* CLI `python -m tetocommit.benchmark` dan pemicu di dashboard. | `benchmark.py` (Ethan) |
| **FR-08** | Dashboard Interaktif Dash (3 View) | **Must** | Menyediakan antarmuka web lokal Dash dengan tampilan **Analysis**, **Workers**, dan **Benchmarks**, termasuk status *correctness* yang terlihat jelas dan grafik perbandingan antar variasi jumlah *worker*. | - Seluruh 3 tampilan dirender tanpa error.<br>- *Analysis*: kontrol input, total commit, grafik author, timeline harian, statistik pesan.<br>- *Workers*: jumlah worker, daftar PID, batch selesai, durasi, error.<br>- *Benchmarks*: grafik waktu, throughput, speedup vs ideal linear, variabilitas, CPU/RAM, badge `Correctness: PASS/FAIL`. | `app.py`, `tetocommit/charts.py` (Jessica) |
| **FR-09** | Ekspor CSV Hasil Analisis & Benchmark | **Must** | Mengekspor `AnalysisSummary` dan daftar `BenchmarkResult` menjadi file CSV yang dapat diunduh dari dashboard maupun disimpan ke `results/`. | - CSV memiliki header kolom konsisten dan dapat dibuka tanpa kerusakan kolom.<br>- Seluruh sel string yang diawali `=`, `+`, `-`, `@`, `\t`, `\r` tersanitasi sebelum ditulis ke CSV. | `exporter.py` (Jhonson) |

---

## 6. Non-Functional Requirements (`NFR-01` – `NFR-07`)

### 6.1 Kualitas Teknis, Reproducibility, dan Portabilitas
| ID | Kategori | Requirement & Target Terukur |
|---|---|---|
| **NFR-01** | **Correctness** | 100% hasil `AnalysisSummary` pada mode paralel (1, 2, 4 worker) wajib identik dengan eksekusi sekuensial (`parallel_summary == sequential_summary`). Batch gagal tidak boleh memalsukan hasil; eksekusi dengan error ditandai gagal secara eksplisit. |
| **NFR-02** | **Reproducibility & Integritas** | Benchmark memakai korpus `CommitRecord` in-memory yang identik pada seluruh konfigurasi dan 5 repetisi, dengan tanggal UTC (`DEC-04`). Dilarang keras menambah `time.sleep()` atau *artificial delay*. Spesifikasi perangkat keras Windows (CPU, core fisik/logikal, RAM, OS, versi Python) wajib dicatat di `docs/experiment-results.md`. |
| **NFR-03** | **Performa & Portabilitas (Windows)** | Target eksekusi utama adalah **Windows 10/11 (metode `spawn`)** dengan portabilitas Linux/macOS tetap dijaga melalui `pathlib.Path` dan guard `if __name__ == "__main__":`. Batas aman default (`max_commits = 50000`, `subprocess` timeout `60s`) diterapkan; benchmark berat disarankan via CLI runner agar bebas timeout browser. |
| **NFR-05** | **Usability & Visualisasi** | Grafik Plotly memakai palet warna ramah buta warna, label sumbu dengan satuan (`detik`, `commit/detik`, `%`, `MB`), indikator loading (`dcc.Loading`), dan penguncian tombol saat eksekusi berjalan. |
| **NFR-06** | **Maintainability & Akuntabilitas** | Mengikuti Struktur Repo Final (`app.py`, `tetocommit/`, `tests/`, `data/`, `results/`, `docs/`). Setiap modul dilengkapi *type hints* dan *docstring* ringkas agar ketujuh anggota mampu menjelaskan komponennya masing-masing. |
| **NFR-07** | **Dokumentasi & Pelaporan Jujur** | Jika *spawn overhead* pada Windows menyebabkan mode paralel lebih lambat dari sekuensial pada dataset tertentu, hasil tersebut wajib dilaporkan apa adanya dengan analisis Hukum Amdahl dan biaya IPC. |

### 6.2 Keamanan / Secure Coding (`NFR-04`)
| Sub-ID | Aspek Keamanan | Risiko Jika Diabaikan | Kontrol Wajib (Alternatif Aman) |
|---|---|---|---|
| **NFR-04.1** | Validasi Path & Input | *Path traversal* (`..`), pembacaan non-direktori, symlink ke direktori sistem sensitif, atau DoS memori dari parameter ekstrem. | Normalisasi path dengan `Path(raw).resolve(strict=True)`, cek `is_dir()`, validasi melalui `git rev-parse --git-dir`. Batasi `worker_count` integer `1..8`, `batch_size` `1..10000`, dan `max_commits` `1..100000`. |
| **NFR-04.2** | Eksekusi Subprocess `git` | *Command injection*, prompt kredensial interaktif membuat hang, eksekusi hook/alias repo, atau error `dubious ownership`. | **DILARANG** `shell=True`. Gunakan argumen berbentuk `list`: `["git", "-C", str(repo_path), "--no-pager", "log", ...]`. Pasang `timeout=60` dan `GIT_TERMINAL_PROMPT=0`. Hanya jalankan perintah `git log` *read-only* (tidak menjalankan hook repo). Jika terjadi error `dubious ownership`, laporkan pesan jelas agar pengguna menjalankan `git config --global --add safe.directory <path>` secara eksplisit tanpa menonaktifkan pemeriksaan keamanan Git secara global. |
| **NFR-04.3** | CSV / Formula Injection | Nama author atau pesan commit diawali `=`, `+`, `-`, `@`, `\t`, atau `\r` dapat memicu eksekusi formula saat CSV dibuka di Excel/spreadsheet. | Di `exporter.py`, setiap sel bertipe teks yang diawali karakter `('=', '+', '-', '@', '\t', '\r')` (termasuk setelah spasi awal) wajib diawali apostrof `'` sebelum ditulis via `csv.writer`. |
| **NFR-04.4** | Rendering Dash (XSS) | Nama author atau pesan commit berisi tag HTML/JavaScript dieksekusi di browser. | Gunakan komponen teks standar Dash (`html.Div`, `html.Td`, `dcc.Graph`) yang melakukan *auto-escaping*. **DILARANG** memakai `dangerously_allow_html=True` pada `dcc.Markdown` atau menyuntikkan HTML mentah. |
| **NFR-04.5** | Konfigurasi Server Dash | Server terekspos ke jaringan luar atau `debug=True` membuka debugger interaktif Werkzeug (risiko RCE). | Jalankan Dash hanya di `127.0.0.1` (`host="127.0.0.1"`) dengan `debug=False` sebagai default saat aplikasi dijalankan dan didemokan. |
| **NFR-04.6** | Privasi & *Data Minimization* | Kebocoran alamat email pribadi kontributor pada ekspor CSV, tangkapan layar laporan, atau GitHub publik. | Ekstrak hanya nama tampilan (`%aN`, menghormati `.mailmap`), **jangan menyimpan atau mengekspor email** (`%ae`). `data/sample_commits.json` hanya memuat data sintetis/publik non-sensitif; repo privat tim tidak diunggah ke GitHub. |
| **NFR-04.7** | Dependensi & Supply Chain | Kegagalan instalasi ulang atau masuknya dependensi tak perlu berisiko *supply chain*. | Pin seluruh versi paket secara eksak (`==`) di `requirements.txt`, minimalkan dependensi inti (`dash`, `plotly`, `psutil`, `pytest`), dan **jangan** memasukkan `pydriller`. |
| **NFR-04.8** | Secrets & `.gitignore` | Kredensial, file `.env`, dump data lokal besar, atau file sementara ter-commit ke repositori. | Nol *hardcoded secret* di seluruh file. `.gitignore` mencakup `.env`, `.venv/`, `__pycache__/`, `*.pyc`, dump data lokal tambahan, serta hasil sementara yang tidak dipublikasikan. |
| **NFR-04.9** | Logging & Error Handling | Stack trace atau path direktori sensitif pengguna bocor di UI web. | Catat detail teknis di logger internal (`logging`), tampilkan pesan error ringkas yang ramah pengguna di dashboard. |
| **NFR-04.10** | Keamanan IPC Antar-Proses | Kegagalan *pickling* pada `spawn` Windows atau kondisi balapan dari objek *live*. | Kirim hanya struktur data polos berbasis `dataclass` (`CommitRecord`, `Task`, `PartialSummary`, `WorkerResult`) berisi tipe primitif/koleksi standar; dilarang mengirim komponen Dash, handler file, atau objek `subprocess`. |
| **NFR-04.x** | Item OWASP Tidak Relevan | — | **SQL Injection** (tidak relevan karena tidak ada database SQL); **CSRF / Broken Authentication / Session Management** (tidak relevan karena aplikasi berjalan lokal *single-user* tanpa fitur login maupun sesi pengguna). |

---

## 7. Struktur Data Bersama (`tetocommit/models.py`)

Seluruh struktur memakai `@dataclass` agar *picklable* di Windows `spawn`:

| Struktur | Field & Tipe | Catatan Desain |
|---|---|---|
| **`CommitRecord`** | `sha: str`, `author: str`, `timestamp: str` (ISO-8601 UTC), `date_utc: str` (`YYYY-MM-DD`), `message: str` | Tanpa field `email` (`NFR-04.6`). `date_utc` diturunkan dari *author date* (`%aI`) dalam UTC (`DEC-04`). |
| **`Task`** | `job_id: str`, `batch_id: int`, `records: list[CommitRecord]` | Unit *batch* independen; satu commit berada di tepat satu `batch_id`. |
| **`PartialSummary`** | `total_commits: int`, `by_author: dict[str, int]`, `by_date: dict[str, int]`, `by_category: dict[str, int]`, `word_counts: dict[str, int]` | Keluaran pemrosesan satu `Task`. |
| **`WorkerResult`** | `batch_id: int`, `worker_pid: int`, `summary: PartialSummary \| None`, `elapsed_seconds: float`, `error: str \| None` | Jika `error` bukan `None`, `summary` wajib `None`. |
| **`AnalysisSummary`** | `total_commits: int`, `by_author: dict[str, int]`, `by_date: dict[str, int]`, `by_category: dict[str, int]`, `word_counts: dict[str, int]` | Hasil agregasi akhir tanpa duplikasi `batch_id`. |
| **`BenchmarkResult`** | `mode: str`, `workers: int`, `batch_size: int`, `repetition: int`, `total_commits: int`, `elapsed_seconds: float`, `throughput: float`, `speedup: float`, `efficiency: float`, `cpu_percent_avg: float`, `cpu_percent_peak: float`, `memory_mb_peak: float`, `matches_sequential: bool` | Waktu ekstraksi Git dicatat terpisah agar tidak mencemari waktu pemrosesan paralel. |

---

## 8. Constraint & Asumsi

1. **Constraint Akademik:** Proyek berjalan minggu 1–15, deadline pertemuan ke-14, dikerjakan 7 mahasiswa dengan evaluasi individu minimal nilai 60 dan nilai 0 jika tidak mengerjakan keseluruhan proyek.
2. **Constraint Platform:** Target utama adalah **Windows** (`multiprocessing` menggunakan `spawn`), dengan Git CLI tersedia di `PATH` dan Python 3.10+.
3. **Asumsi Repositori Uji (`ASM-05`):** Karena repo benchmark besar belum ditetapkan tim, ditetapkan syarat minimal untuk benchmark skala besar: 1 repositori uji kecil/menengah (~1.000–3.000 commit) dan 1 repositori Git open-source lokal berukuran besar (>= 15.000 commit pada `HEAD`) untuk mengamati efek beban CPU nyata terhadap *spawn overhead*.

---

## 9. Risiko & Mitigasi (`RISK-01` – `RISK-08`)

| ID | Risiko | Dampak | Mitigasi |
|---|---|---|---|
| **RISK-01** | **Overhead `spawn` Windows membuat paralel lebih lambat dari sekuensial** | Penilaian analisis kinerja turun jika gagal dijelaskan secara ilmiah | Uji pada korpus commit besar (>= 15k commit) + analisis teks penuh (`%B`) tanpa *artificial delay* (`DEC-05`), lalu analisis *spawn overhead* & Hukum Amdahl di laporan. |
| **RISK-02** | **Recursive spawning / `RuntimeError` `multiprocessing` di Windows** | Aplikasi crash saat tombol Run/Benchmark ditekan | Wajib guard `if __name__ == "__main__":` di `app.py` dan `benchmark.py`; modul `tetocommit/` bebas eksekusi top-level; pool dibuat di `workers.py`. |
| **RISK-03** | **UI Dash membeku/timeout saat benchmark 20 run pada repo besar** | Demo terganggu atau double-submit | Sediakan CLI `python -m tetocommit.benchmark` untuk eksperimen berat; gunakan `dcc.Loading`, tombol disabled saat proses, dan batas `max_commits` aman di UI. |
| **RISK-04** | **Hasil paralel berbeda dengan sekuensial (double-count / kehilangan batch)** | Melanggar `NFR-01` (`paralel == sequential`) | Validasi cakupan batch (`sum == total`), gunakan `seen_batch_ids: set[int]` saat agregasi, dan uji otomatis di `test_workers.py`. |
| **RISK-05** | **Kewajiban lisensi GPL-3.0 dari referensi** | Pelanggaran kepatuhan lisensi apabila menyalin kode | Tulis ulang 100% kode dari nol; cantumkan atribusi inspirasi; jika memilih MIT di `LICENSE`, pastikan 0 baris disalin dari sumber GPL-3.0 (atau gunakan GPL-3.0 jika ragu). |
| **RISK-06** | **Error `dubious ownership` (`safe.directory`) di Windows** | Ekstraksi repo demo gagal di laptop anggota/dosen lain | Deteksi di `collector.py` dan tampilkan perintah perbaikan ramah ke pengguna (`NFR-04.2`). |
| **RISK-07** | **Ketidakseimbangan pemahaman di antara 7 anggota** | Risiko anggota mendapat nilai < 60 saat tanya jawab | Kepemilikan modul jelas per orang, *cross-review* PR wajib, dan tiap anggota mempresentasikan komponen masing-masing. |
| **RISK-08** | **Repo benchmark besar belum dipilih hingga mendekati deadline** | Pengambilan data eksperimen terlambat | Tetapkan pemilihan repo benchmark paling lambat pada Milestone 1–2 di `docs/project-plan.md`. |

---

## 10. Traceability Rubrik, Sub-CPMK, & Success Metrics

### 10.1 Daftar Sub-CPMK RPS (`FM-FKT-20-01`)
> **Catatan:** Salinan RPS `FM-FKT-20-01` yang tersedia mencantumkan kode Sub-CPMK berikut tanpa teks deskripsinya. Deskripsi dipertahankan sebagai placeholder `[isi deskripsi dari RPS]` agar tidak mengarang di luar sumber resmi.

| Kode Sub-CPMK | Deskripsi Resmi RPS | Keterkaitan di TetoCommit |
|---|---|---|
| **Sub-CPMK 10-1-6** | `[isi deskripsi dari RPS]` | Pemecahan masalah dan perancangan arsitektur pemrosesan paralel (`models.py`, `collector.py`, `workers.py`) |
| **Sub-CPMK 10-1-7** | `[isi deskripsi dari RPS]` | Implementasi *multiprocessing* (*virtual workers*), pembagian *batch*, dan agregasi deterministik (`workers.py`, `analyzer.py`) |
| **Sub-CPMK 10-1-8** | `[isi deskripsi dari RPS]` | Pengukuran kinerja eksekusi paralel (*execution time*, *throughput*, *speedup*, CPU/memori via `metrics.py` & `benchmark.py`) |
| **Sub-CPMK 10-2-3** | `[isi deskripsi dari RPS]` | Analisis hasil eksperimen paralel vs sekuensial, *overhead* IPC/`spawn`, dan Hukum Amdahl (`experiment-results.md`) |
| **Sub-CPMK 10-2-4** | `[isi deskripsi dari RPS]` | Visualisasi metrik performa dan hasil pemrosesan pada dashboard interaktif (`app.py`, `charts.py`, `exporter.py`) |
| **Sub-CPMK 10-2-5** | `[isi deskripsi dari RPS]` | Dokumentasi teknis, penyusunan kesimpulan efisiensi sistem, dan presentasi/demo kelompok (`report.md`, `README.md`) |

### 10.2 Pemetaan Rubrik Penilaian ke Requirement & Indikator Keberhasilan

| Kriteria Rubrik (Bobot) | Sub-CPMK Terkait | ID Requirement | File Target | Indikator Keberhasilan Terukur |
|---|---|---|---|---|
| **Implementasi Kode (25%)** | `10-1-6`: `[isi deskripsi dari RPS]`<br>`10-1-7`: `[isi deskripsi dari RPS]` | `FR-01`..`FR-05`, `NFR-01`, `NFR-03`, `NFR-04` | `tetocommit/models.py`, `collector.py`, `analyzer.py`, `workers.py`, `tests/*.py` | Aplikasi berjalan pada Windows untuk `sequential`, `1`, `2`, `4` worker; seluruh `pytest` lulus; `matches_sequential == True`. |
| **Analisis Metrik Kinerja (20%)** | `10-1-8`: `[isi deskripsi dari RPS]`<br>`10-2-3`: `[isi deskripsi dari RPS]` | `FR-06`, `FR-07`, `NFR-02`, `NFR-07` | `tetocommit/metrics.py`, `benchmark.py`, `docs/experiment-results.md`, `results/*.csv` | >= 20 baris data benchmark terstandar (4 mode × 5 repetisi) dengan median, variabilitas, throughput, speedup, efisiensi, CPU/RAM `psutil`, dan analisis Amdahl. |
| **Visualisasi Dashboard (20%)** | `10-2-4`: `[isi deskripsi dari RPS]` | `FR-08`, `FR-09`, `NFR-05` | `app.py`, `tetocommit/charts.py`, `exporter.py` | 3 view Dash aktif tanpa error; grafik perbandingan antar jumlah worker informatif (satuan jelas, variabilitas, palet ramah buta warna); CSV aman dari *formula injection*. |
| **Presentasi Proyek (20%)** | `10-2-5`: `[isi deskripsi dari RPS]` | `NFR-06` | `app.py`, seluruh paket `tetocommit/` | Demo live lancar; ke-7 anggota mampu menjelaskan alur simulasi, konsep sistem terdistribusi, dan modulnya (nilai per mahasiswa >= 60). |
| **Kualitas Laporan & Kesimpulan (15%)** | `10-1-6..10-2-5`: `[isi deskripsi dari RPS]` | `NFR-02`, `NFR-07` | `README.md`, `docs/project-plan.md`, `architecture.md`, `experiment-results.md`, `report.md` | Seluruh dokumen lengkap, konsisten antar-file, dan menyajikan kesimpulan objektif tentang efisiensi sistem paralel satu mesin. |

---

## 11. Referensi & Atribusi

| Sumber Referensi | Lisensi | Apa yang Diambil sebagai Inspirasi | Apa yang Ditulis Mandiri oleh Tim |
|---|---|---|---|
| [`MikolajSzafraniecUPDS/commits-analyzer`](https://github.com/MikolajSzafraniecUPDS/commits-analyzer) | **GPL-3.0** | Konsep alur utama: ekstraksi riwayat commit Git, ringkasan aktivitas developer, dan dashboard interaktif. | Seluruh modul `tetocommit/`, eksekusi paralel `multiprocessing`, coordinator batching, metrik `psutil`, dan UI Dash (`app.py`, `charts.py`) **ditulis ulang 100% dari nol**. |
| [`ejwa/gitinspector`](https://github.com/ejwa/gitinspector) | **GPL-3.0** (`GPL-3.0-or-later`) | Jenis metrik statistik repositori: kontribusi commit per *author* dan timeline aktivitas harian. | Seluruh logika penghitungan di `analyzer.py` dan ekspor CSV di `exporter.py` **ditulis ulang 100% dari nol**. |
| [`ishepard/pydriller`](https://github.com/ishepard/pydriller) | **Apache-2.0** | Pembanding struktur konseptual field metadata commit (`hash`, `author`, `author_date`, `msg`). **Bukan dependensi.** | Ekstraksi langsung via `subprocess` `git log` di `collector.py` dan definisi `CommitRecord` di `models.py`. |
