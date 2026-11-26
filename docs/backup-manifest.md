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
- Code archive (same tree, working-copy form): `nyc-atlas-code-a2e55f6.tgz.part00/01/02`,
  Drive ids `1qGtKbggEdvTKg20qfKuBt1VksUHDRwUy`, `1gfso_hzZSIbBtraWFje8_AL74y_mJBfc`,
  `11eycg5LoQaiRInp6Lx6D737Zo2oRNvCc`; sidecar `nyc-atlas-code-a2e55f6.sha256`,
  Drive id `11l2dfk_3EXJqlwWi5jZ0vzLujf2sXcQI`; assembled tgz sha256
  e9b1042d80c2fe6afaa261770abe0d9148aa5b7627396a78aa5d1c679a183d7c.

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

### Usable code archive 2026-11-25 - HEAD ecb3f31 (tgz 34,403,272 bytes, 3 parts)
- `citibike-causal-archive-20261125.tgz.part.00`, Drive id `1l1-WsQ4PVXG8FBvntK_ZvKQYhjTZn5Wn`
- `citibike-causal-archive-20261125.tgz.part.01`, Drive id `1S7WCnol60XwuMvdQG1F0JmdpKtq9KxYz`
- `citibike-causal-archive-20261125.tgz.part.02`, Drive id `1u7-0FYghJ5JwMHkbNOOeaNEcxrF0Ur09`
- sidecar: `citibike-causal-archive-20261125.sha256.txt`, Drive id `1OUNZ235fiKR-254LWXMEKqemtpNUKL4C`
- Assembled tgz sha256 `a1c5d2f9ecc24796395e1dc16b37d57164eb9e93d8f8cd543652d155f544ec00`
- Contents: src/ tests/ docs/ results/ tools/ README.md (HANDOFF.md and
  data/ excluded). docs/coverage-manifest.md carries the exact month sets
  and gaps. Transport validation 2026-11-25: re-downloaded parts matched.
