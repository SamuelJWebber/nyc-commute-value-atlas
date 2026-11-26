# Backup manifest

Durable backup = numbered git bundle uploaded to Google Drive. Since v33 the repo
exceeds the 25 MB single-file Drive limit, so bundles ship as ordered part files
plus a sha256 sidecar.

## Restore procedure (v33 and later)

1. Download every part for the version, in name order (part-aa, part-ab, ...).
2. Concatenate in order: `cat *.part-aa *.part-ab > repo.bundle`
3. Verify: `sha256sum repo.bundle` must equal the hash in the version's
   `.sha256.txt` sidecar (and below).
4. `git clone repo.bundle restored && cd restored && git checkout <branch>`
   (clone warns "remote HEAD refers to nonexistent ref"; check out the branch
   listed by `git branch -a`).

## Versions

### v42 - HEAD a2e55f6 (2026-11-25) - all 50 candidates adjudicated; runs 19-22 (A15-A17, A51, E2, E5); A49 rerun record
- sha256 (assembled bundle): 6de1ca576bf859e28ce3312146fc2c4ce7b46d08fa048837ad66459287f20f46
- part00: Drive id `1vrmHs4MKAchMiwUR-yM-BaiX94ieSYcX` (15,728,640 bytes)
- part01: Drive id `1QMoCXlFv3gw04qCEWiBgCwshy5h8HsOo` (15,728,640 bytes)
- part02: Drive id `1aR60zyJk8rkeglYSzhDO987A_hKt6FPC` (6,954,160 bytes)
- sidecar: `nyc-atlas-v42-parts.sha256`, Drive id `1ELckYF8yeO4SIy-V6VuNondWvxQwez2i`
- Transport validation 2026-11-25: parts re-downloaded from Drive,
  concatenation hash matched the assembled-bundle sha256, fresh clone from
  the re-downloaded bytes showed HEAD a2e55f6 with results/fm_swap_2025_did.json
  and results/e5_fare_2026_did.json present.

### v41 - HEAD 1fbaa3f (2026-11-25) - runs 8-18 corrections, 202404 panel, full-sample primaries
- sha256 (assembled bundle): fba6caf17783683f979e020f98534de8309f67693c53a714d956c77358e02b4f
- part-aa: Drive id `1ytKRWvs7HKy_NLJJwD8ace5Lg8xynrE3` (16,000,000 bytes)
- part-ab: Drive id `1R7Ghbp8elv_RWz7_ev0OJx-T6rKHVr7J` (16,000,000 bytes)
- part-ac: Drive id `1tFBXrz7jIpxb2rnfUpy46a1WTt3aXr_b` (4,300,768 bytes)
- sidecar: `nyc-commute-value-atlas-v41.sha256.txt`, Drive id `1bw-r7lLNEiSn2-Ta_d03Z_3sF5YjOvoa`
- Transport validation 2026-11-25: parts re-downloaded, hash matched,
  fresh clone from remote bytes showed HEAD 1fbaa3f.

### v40 - HEAD bb26f5f (2026-11-25) - Kaggle 2025 GBFS validated, A49 supply verified + inference caveats
(v39 was built at 9c9b2d0 and locally verified but superseded by v40 before upload.)
- sha256 (assembled bundle): ff8121e0cb012d9c541155fbd498f37e8c8899bbb925c930028ef80560bcf2b8
- part-aa: Drive id `1QpTomfmDpAU3TkZsRaVW5FfEAZIk4o0R` (16,000,000 bytes)
- part-ab: Drive id `1x9Kr4UhWHCjisl5R8N_i39OB-R58xtIt` (16,000,000 bytes)
- part-ac: Drive id `1zzR41tjbHl8MuAFnU-riH9UkWtUrufGv` (2,914,267 bytes)
- sidecar: `nyc-commute-value-atlas-v40.sha256.txt`, Drive id `1AvzFODvOmRLFu55FN9ON1X9huxxK-xFf`
- Transport validation 2026-11-25: parts re-downloaded, hash matched,
  fresh clone from remote bytes showed HEAD bb26f5f.

### v38 - HEAD dfdc529 (2026-11-25) - A49 via JC dataset, A50 descriptive, JC panels
- sha256 (assembled bundle): 9d5f139ae5926691f212e372610b206b02a5d8d5397483a773b39b06966316dc
- part-aa: Drive id `1neMgVvunwVu8vUSmdbO02eYw8rR7Z_Qg` (16,000,000 bytes)
- part-ab: Drive id `1OWxt4h4q1XdNVZD7jNRd_JNRWhU1iDRR` (16,000,000 bytes)
- part-ac: Drive id `1NtWCvjJqi30CVWkKTZaNCdai4bWOCH8V`
- sidecar: `nyc-commute-value-atlas-v38.sha256.txt`, Drive id `11_2JvRbpcsKiIog5QOH4ZctETFaUfVcM`
- Transport validation 2026-11-25: parts re-downloaded, hash matched,
  fresh clone from remote bytes showed HEAD dfdc529.

### v37 - HEAD def8ba2 (2026-11-25) - A30/A31/A48 executed, A49 blocked, 2026-01..03 panels
- sha256 (assembled bundle): 8498b4cd163467898368187c125d3172483bf4097b144a820e4a3191c5050945
- part-aa: Drive id `1ETchqJq8ztuwl8HiFkejQDnAYe_SvQBh` (16,000,000 bytes)
- part-ab: Drive id `1midGSBsU629TH-NxEg0l8ToQE1vU9596` (16,000,000 bytes)
- part-ac: Drive id `1E_K1oSvNrB97diOZTjg928MK7CyAMvVw`
- sidecar: `nyc-commute-value-atlas-v37.sha256.txt`, Drive id `1S0mcOcU04M8LdfTl_cj1RN4bHOhdEWAb`
- Transport validation 2026-11-25: parts re-downloaded, hash matched,
  fresh clone from remote bytes showed HEAD def8ba2.

### v36 - HEAD 33af00f (2026-11-25) - 3 cohort results, corrected estimands (3 parts now)
- sha256 (assembled bundle): 496e06f5a8fe0cb924e8d30510dba10b2e47f156c57a544d10869f10abe50fab
- part-aa: `nyc-commute-value-atlas-v36.bundle.part-aa`, 16,000,000 bytes,
  Drive id `1_KbGucCP60bvdrBsLZm2EWd9UIGoGn3m`
- part-ab: `nyc-commute-value-atlas-v36.bundle.part-ab`, 16,000,000 bytes,
  Drive id `1rYdlWExkkAUkFNCfWzafmp8Zko1CA7ME`
- part-ac: `nyc-commute-value-atlas-v36.bundle.part-ac`, 19,118 bytes,
  Drive id `1j1FvFSGC1nSnNnZDHKIGoDFqUBQDdCnA`
- sidecar: `nyc-commute-value-atlas-v36.sha256.txt`, Drive id `1DjZ86bgXP-c9pJ9RGK5LlpFzYgLwV-lN`
- Transport validation 2026-11-25: 3 parts re-downloaded from Drive,
  concatenation hash matched, fresh clone from re-downloaded bytes showed
  HEAD 33af00f. NOTE: repo now needs 3 parts (past 32MB).

### v35 - HEAD 8d05024 (2026-11-25) - corrected weekend DiD estimands + 2025 weather
- sha256 (assembled bundle): 653d46b59ff79863017ea3aef391d9abd8854913c955074f62ddc3d524003024
- part-aa: `nyc-commute-value-atlas-v35.bundle.part-aa`, 16,000,000 bytes,
  Drive id `1C-YrWVUVQOlbNAaEw_WOTm_j8zNj9ymz`
- part-ab: `nyc-commute-value-atlas-v35.bundle.part-ab`, 15,942,898 bytes,
  Drive id `103A9fLpYN1-7yrVQIlVeyrBKlWStLQP1`
- sidecar: `nyc-commute-value-atlas-v35.sha256.txt`, Drive id `1zDaWvAXDPLr-Zj1LHbzQk0_T0CzvNegV`
- Transport validation 2026-11-25: parts re-downloaded from Drive, concatenation
  hash matched, fresh clone from re-downloaded bytes showed HEAD 8d05024.

### v34 — HEAD 10921bc (2026-11-25) — first weekend-closure DiD + manifest
- sha256 (assembled bundle): fec7ac6458d06ff23e45633f029a8132ba74874a96142dc3143182ce9a7a125f
- part-aa: `nyc-commute-value-atlas-v34.bundle.part-aa`, 16,000,000 bytes,
  Drive id `1ZF6wm7jj2WfdCgCkKJ4pjWyaNrPEd3qN`
- part-ab: `nyc-commute-value-atlas-v34.bundle.part-ab`, 15,798,443 bytes,
  Drive id `1Li4mJAzwgY16rTv5RaPtQJFSvr0BUqeK`
- sidecar: `nyc-commute-value-atlas-v34.sha256.txt`, Drive id `1g8k7fjiIJ2M9l33EgRMbgWmakpCgsZqa`
- Transport validation 2026-11-25: parts re-downloaded from Drive, concatenation
  hash matched, fresh clone from re-downloaded bytes showed HEAD 10921bc.

### v33 — HEAD f4fda62 (2026-11-25) — 2025 station-day panels complete
- sha256 (assembled bundle): 507580748dd6675be2c058146481e9dfb6b561fc5dd94d4c057880063f3acb88
- part-aa: `nyc-commute-value-atlas-v33.bundle.part-aa`, 16,000,000 bytes,
  Drive id `1ahQDUHKmr1DCzqztrUKcJFlVd35tiVpM`
- part-ab: `nyc-commute-value-atlas-v33.bundle.part-ab`, 15,988,852 bytes,
  Drive id `1n8__i9duHMtcWAx_Kle5vM-Txu0gXsBQ`
- sidecar: `nyc-commute-value-atlas-v33.sha256.txt`, Drive id `1v1ysKwljJOcWqLijhnWLIhSGtjHu-w-h`
- Transport validation 2026-11-25: parts re-downloaded from Drive, concatenation
  hash matched, fresh clone from the re-downloaded bytes showed HEAD f4fda62
  with all 12 2025 panels present.

### v32 — HEAD 13d822c (single file, 18,803,137 bytes)
- `nyc-commute-value-atlas-v32.bundle`, Drive id `1pI9cETnNYWHs4xVOpalIZ-5UyTZGFWGX`

### v31 — HEAD f70f14d
- `nyc-commute-value-atlas-v31.bundle`, Drive id `1ZkRZOsZ4ew929YqiKEL1sbr-OoEwr2Ah`

### v30 — HEAD 6c0b3a2
- `nyc-commute-value-atlas-v30.bundle`, Drive id `1merhB6aQfVcHtKxhvR9ox6DwGIiitGQO`

### v29 — HEAD c1804e5
- `nyc-commute-value-atlas-v29.bundle`, Drive id `1QPFb2ngFWEFznNLuIvgiEZELTrVI_YqV`

Earlier versions (v26-v28) exist in Drive; ids in the audit trail. Restore is
always: clone bundle, checkout branch, verify HEAD matches this manifest.

### v43 - HEAD b32afb1 (bundle 42,439,424 bytes, 3 parts)
- `repo-v43.bundle.part.00`, Drive id `1DiXJqvurQz5QUOl4Do5Ut-UHFJKUPsxT`
- `repo-v43.bundle.part.01`, Drive id `1Hran3ab7zg3Dbp0AywGG-2PrHgrAD7MO`
- `repo-v43.bundle.part.02`, Drive id `1HsTHOwDQv6vim8qZH6w-oQ1YdIunO6fs`
- sidecar: `repo-v43.sha256.txt`, Drive id `1cuoHisGL_VT_dsuFOZDtYGD9xVnTrjJX`
- Assembled bundle sha256 `90a321f5c18328b070d435e5391c251f002f2538f03135bf274ff3775ddf2344`
- Transport validation 2026-11-25: parts re-downloaded from Drive, per-part
  hashes matched, concatenation hash matched, fresh clone from the
  re-downloaded bytes showed HEAD b32afb1, `git fsck --strict` clean.

### v44 - HEAD ecb3f31 (bundle 43,944,994 bytes, 3 parts)
- `repo-v44.bundle.part.00`, Drive id `1BRfnLFGxBBFBgdyLLijoH6am2PbTRDkB`
- `repo-v44.bundle.part.01`, Drive id `1QjuWlruxOfdji52FiOplOCSTWf_ieH3B`
- `repo-v44.bundle.part.02`, Drive id `1yK5Uca2EhhR9kB3aQj0fFFcXKv4hQsec`
- sidecar: `repo-v44.sha256.txt`, Drive id `1f5SAVu9K6eShPb7pCUuLzCFpZGAGwH5f`
- Assembled bundle sha256 `247988ee1e8da041b20078fb028a23f37bdb9abed58f4f6cf2848c53e24ee64f`
- Transport validation 2026-11-25: parts re-downloaded from Drive, per-part
  hashes matched, concatenation hash matched, fresh clone from the
  re-downloaded bytes showed HEAD ecb3f31, `git fsck --strict` clean.

### Usable code archive 2026-11-25 v2 (single-download ZIPs)
- `citibike-causal-code-20261125-v4.zip` (178 entries: README.md, LICENSE,
  pyproject.toml, uv.lock, src/, tests/, docs/, tools/, results/ except
  station_day panels, data/ small bundled inputs), Drive id
  `1F2Iszw8elaL6v2wGjYrEJ-j1E9qHsL5E`. Its sha256 is recorded in the backup
  report, not embedded here (a package cannot contain its own hash).
- Station-day panel outputs ship as two standalone ZIPs (no reassembly):
  `citibike-causal-outputs-stationday-20261125-parta.zip` (14,501,244 bytes, 18 files),
  Drive id `1UnFXrTuxqZtnFFXKReJ8zg4H_id_Xc7C`; `...-partb.zip`
  (14,343,846 bytes, 21 files), Drive id `13-_UVHoI5qDKZTcOS84ynkW0l0FdVkJB`.
- Contents: working tree minus raw multi-GB tripdata inputs (data/kaggle and
  downloaded zips excluded). docs/coverage-manifest.md carries the exact month
  sets and gaps. Transport validation 2026-11-25: all three re-downloaded from
  Drive, sha256 matched, zip integrity test clean; 76/76 tests pass from the
  extracted code ZIP.

### Backup v45 2026-11-25 (HEAD 104f416, A49 level-2 verification)
- git bundle sha256 `98b29afe9c8a03a37f1e9c9ae4799e823183326f68e729dd9494d47b3b281bb3`,
  43,903,527 bytes, split into 3 parts (15,728,640 / 15,728,640 / 12,446,247).
- Drive parts: `1RKX2h6by14jxSjIEq5r8wRNJ_yfdA9At` (part.00),
  `1-tpOBOAUipJfHzV0Tc8ziXb7SbVEglhM` (part.01),
  `1QIwLdlnKPF5q-I1pODkj3tfHxGPOcG91` (part.02);
  sha256 sidecar `1h9KDYGZmX7TXP-hC7k8MThqn6_vLrRN9`.
- Transport validation 2026-11-25: parts re-downloaded from Drive, per-part
  hashes matched, concatenation hash matched, fresh clone showed HEAD 104f416,
  `git fsck --strict` clean.
- Code archive v5 `citibike-causal-code-20261125-v5.zip` (188 entries,
  5,494,681 bytes, sha256 34d00d9cd9382f28aa64b3cfcde62ea98a9181b8abf721721128cfc4c3090bb2)
  updated in place on stable Drive id `1F2Iszw8elaL6v2wGjYrEJ-j1E9qHsL5E`;
  round-trip download hash matched; 76/76 tests pass from the re-downloaded
  unpack. Adds vs v4: A49 check script, 6 figure PNGs, .gitignore, CI workflow
  (v4 selection had excluded dotfiles and results/figures; none removed).

### Backup v47 2026-11-26 (HEAD 571bb94, cross-event synthesis + final report + plain chart)
- git bundle sha256 `4a41ca5dea9a04002b4deda9827ec2efd6e3097a902061973783ac5ebfc585e8`,
  44,447,523 bytes, split into 3 parts (15,728,640 / 15,728,640 / 12,990,243).
- Drive parts: `1n4MoNYNq3cTRxAakX1ZBLASMmX23Zd3d` (part.00),
  `1W4rpWIarfUi3yUXTeWJQde3S9QFt6Ws2` (part.01),
  `1RF-TZk0ffSJRQYEde5Cb1hR1ZKawzi_V` (part.02);
  sha256 sidecar `citibike-causal-backup-v47-20261126.sha256.txt`,
  Drive id `16NZpinlY3DzaY92RqHeQQVyHNKTiViVP`.
- Transport validation 2026-11-26: parts re-downloaded from Drive, per-part
  hashes matched, concatenation hash matched, fresh clone from the
  re-downloaded bytes showed HEAD 571bb94, `git fsck --strict` clean.
- Code archive v7 `citibike-causal-code-20261126-v7.zip` (201 entries,
  5,948,557 bytes, sha256 ce0924acd42207b63647fdf0c02b40a4d712da0d8aad689706b71a5a88f4552d)
  updated in place on stable Drive id `1F2Iszw8elaL6v2wGjYrEJ-j1E9qHsL5E`;
  round-trip download hash matched; 90/90 tests pass from the re-downloaded
  unpack. Adds vs v6: closure synthesis script + results, forest + plain
  charts, final report, exposure corroboration, report corrections.

### Backup v46 2026-11-25 (HEAD 34c5980, A49 weekly-gap figure relabel)
- git bundle sha256 `5bf110a2b94d14138f29df94afd696591eea2ae821ac656573fa4b84b7ba804b`,
  split into 3 parts (15,728,640 / 15,728,640 / 12,420,558).
- Drive parts: `1lMlgx8k14U-kniyHtqJaYlNeVpSlSJb_` (part.00),
  `1lBlLMJAibjYpB4MhTz49KW9eXIg-YmqQ` (part.01),
  `1PwmeugR-YKxceeWigbkG-8huC06eKq8q` (part.02);
  sha256 sidecar `1OEWc_j6Dk8y_3ImsNrEiLUdzEca6eSHp`.
- Transport validation 2026-11-25: parts re-downloaded, per-part hashes
  matched, concatenation hash matched, fresh clone showed HEAD 34c5980,
  `git fsck --strict` clean.
- Code archive v6 `citibike-causal-code-20261125-v6.zip` (188 entries,
  5,509,885 bytes, sha256 659167c95edfa369edd2485b0e70835811406ff43d1082b15e8d7d21c974823e)
  updated in place on stable Drive id `1F2Iszw8elaL6v2wGjYrEJ-j1E9qHsL5E`;
  round-trip download hash matched; 76/76 tests pass from the unpack.
