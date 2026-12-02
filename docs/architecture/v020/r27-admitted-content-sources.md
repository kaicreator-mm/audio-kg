# R27 — admitted real contents as sources of a stage-major plan

Status: candidate code. Offline-tested, and sealed on the V100 host (test
suites, long-360 contract, CPU-side validation of the synthetic long pair).
No real song has been read by any of this code, nothing of it has run on GPU,
and no admission exists for any real-song use. Branch
`research/v0.2.0-a2-r27-admitted-content`, forked from the R25 review head
`7bb94e6`.

## Why

The research chain accepted in R20–R25 takes exactly one input: the sealed
pair of synthetic fixtures, regenerated and compared byte for byte at every
start. Real songs cannot go through it. The task brief's section on real
Myanmar songs requires that the candidate be shown on real material inside the
authorized scope, and the formal record (#204, #213) holds every real-song GPU
experiment at `HOLD_EXACT_CONDITIONAL_PLAN` until an exact experiment has its
own bounded admission. Two things were missing: a chain that can carry real
contents, and a way for an admission to be part of the exact identity of a run
instead of a document next to it.

## What the formal record allows

- Eleven distinct contents have been technically processed by the original
  path (#197 six, #202/#204 three, #182/#186 two), all on the V100 host, under
  the Owner's private-processing authority (#155). Every admission states the
  same limits: exact frozen objects, private temporary copies, no publication,
  no transfer rights, no wider corpus.
- Their durations, read from the two private observation databases (numbers
  only): 102.6–286.9 s, 1918.07 s in total. All lie inside the `long-360`
  profile. No audio remains under the earlier run roots; the temporary sources
  were removed after processing, as those admissions required.
- The producer that processed the six and the three is the same code as the
  qualified producer of the A2 config (#200/#201: producer unchanged between
  those commits). The original path's outputs for those nine contents exist as
  stage payloads in the private databases.
- 44 reference clips exist and are all `UNANNOTATED` (#214). Reference truth
  needs qualified listeners who are independent of the implementer; nothing
  here touches that.
- The provider revision (Drive `revisions.list`) that earlier admissions
  rechecked before and after a transfer was queried by an authorized operator
  outside this environment. No tool for it exists on this machine or on the
  V100 host. The fetch tool below therefore proves object id, size,
  modification time, MD5 and the SHA256 of the retrieved bytes, and says so.

## Design

1. **The source is the original bytes.** `unified.track` hands the input file
   itself to `features.basic` and takes the content identity from its hash. An
   admitted plan does the same: the `source` role of a track is the exact
   admitted file, with its container suffix, and every consumer decodes it with
   the unchanged bounded decoder. The content identity of a stage-major track
   is therefore the admitted content hash — the same identity the historical
   databases use, and the one the opt-in engine matches in production.
2. **Duration comes from the producer's probe.** A synthetic source carries
   its PCM header; an admitted one does not. `acoustic.probe`, the function
   `unified.track` uses, is applied to each snapshot by the parent and by the
   children that need it. The decoded `separation_input` is then the reference
   for every later WAV artifact (one frame), and lies within the producer's own
   stem bound (0.5 s) of the probed source duration. Nothing is taken from a
   manifest.
3. **The admission is part of the identity.** An admitted plan carries an
   `admission` block (issue, comment id, receipt hash). The receipt is a
   private canonical copy of the formal decision with an exact key set: the
   code head and tree, the sealed config hash, the admitted content hashes and
   the maximum number of tracks. The entry refuses an admitted plan without the
   receipt, refuses a receipt issued for other code or another config, and
   refuses any source that is not one of the admitted contents or more tracks
   than admitted. The plan builder applies the same checks.
4. **One to eleven tracks, in order.** `admitted-01 … admitted-NN`. The
   coordinator, the request and every child require exactly that order.
5. **Synthetic behaviour is unchanged.** A synthetic request, report or
   validation record has the same keys as before; the `source_pcm` flag is
   written into a request only for an admitted plan. `stage_major_fixtures.py`
   is not touched: its own hash is part of every sealed fixture manifest.
6. **Private by construction.** An admitted plan, its manifest, its receipt,
   its arm reports and its validation report name content hashes. They are
   written under `umask 077` in private roots and never leave the authorized
   host. Only counts, durations, per-phase times, peaks and equality verdicts
   are publishable.

## Changes

| File | Change |
| --- | --- |
| `stage_major.py` | `ADMITTED_FORMAT`, `ADMITTED_MAX`, `track_ids`, `track_ids_ok`; `check_plan` accepts `stage-major-admitted/1`; `artifact`/`verify_roles` take `source_pcm`; `check_duration` handles a probed source; `run` takes a `probe` and keeps the source suffix on the snapshot |
| `stage_major_admitted.py` (new) | receipt schema and binding to code/config; source root verification; `load` |
| `stage_major_admitted_fetch.py` (new) | bounded acquisition of the selected admitted objects into a private source root, reusing the accepted eleven-content enumeration and provider stat comparison of `materialize_reference.py` |
| `stage_major_boundary.py` | ordered ids of either kind; `source_pcm` recorded only for admitted plans |
| `stage_major_child.py` | ordered ids of either kind; source kind from the request; baseline CPU duration from the producer's probe |
| `stage_major_cpu.py` | `source_duration`; `cpu_phase` accepts one to eleven tracks; `build_observations` duration |
| `stage_major_gpu.py` | `ordered` accepts admitted tracks |
| `stage_major_compare.py` | track count from the plan |
| `stage_major_config.py` | `make_admitted_plan`; `plan --admission --admission-sha`; two new pinned scripts |
| `stage_major_run.py` | admitted branch of `sealed()`; source kind and probe through the context; `adopt`/`stand_ins`/`cpu_validate`; `--admission`; fractional stand-in spans |
| `engine_gpu_differential.py` | sources looked up by manifest name |
| `stage-major-spec-long-r27.json` (new) | the long spec with the r27 candidate path |
| `stage-major-config-long-r27.json`, `stage-major-plan-long-r27.json` (new) | the sealed long contract of the code head |
| `evidence/r27-offline/`, `evidence/r27-seal/` | offline test logs; the V100 seal, its transcripts and scripts |
| `test_stage_major_admitted.py`, `test_stage_major_admitted_fetch.py` (new) | 13 tests |

## Offline tests (this session, before any commit)

| Host | Scope | Result |
| --- | --- | --- |
| WSL Ubuntu, Python 3.14.4 | every research test module by name except `test_feature_context` (librosa) and `test_reference_clip_export` (FFmpeg, POSIX modes), which that host lacks | 168 tests, OK, 6 skipped, exit 0 |
| WSL Ubuntu | the fourteen stage-major modules | 78 tests, OK, 6 skipped, exit 0 |
| WSL Ubuntu | `test_stage_major_engine` | 9 tests, OK, 3 skipped, exit 0 |
| WSL Ubuntu | `test_engine_gpu_differential` | 5 tests, OK, exit 0 |
| Windows, Python 3.14, FFmpeg | the two new modules, `test_stage_major_contract`, the stand-in schema test | OK, 6 skipped (POSIX file modes, `fcntl`), exit 0 |

What the new tests establish: the sealed pair is refused as an admitted plan and
the reverse; a receipt for other code, another config, other contents, more
tracks or a malformed comment is refused; a source root with an extra file, a
non-admitted content, a wrong order, a changed byte, a symlink, a public mode
or a tampered manifest row is refused; an original-byte source is accepted only
with `source_pcm=False` while WAV roles keep their PCM check; the one-frame
rule for a PCM source is unchanged; the coordinator runs an admitted plan end
to end with fake adapters, stops at the first decoded artifact when the probe
disagrees with the decoded audio, and refuses a probe outside the profile;
stand-in spans follow a fractional duration and validate against the real
observation validators; with a stub provider, one object is stat'ed, copied,
hash-checked and stat'ed again, wrong bytes are refused after the copy and a
changed object before it.

The first run of the new coordinator test found a real defect: `check_duration`
indexed the PCM header of the `source` role, which an admitted source does not
have. It would have stopped every admitted run at the `prepare` phase.

## Seal on the V100 host (17:14–17:18Z, 2026-12-02)

Code head `6026e64e1e45a2108db87921ec8db644805e95b8`, tree
`d7ad05550c9189323243bfedc1cca35cdeb5a79f`, delivered by bundle
(`akg-r27-1.bundle`, SHA256 `b142176d…`, verified at both ends) into a fresh
local clone under `operator/research-r27`. Evidence in
`evidence/r27-seal/`; the three host scripts in `evidence/r27-seal/tools/`.

| Step | Result |
| --- | --- |
| Research suite, qualified CPU interpreter | 172 tests OK (159 + 13 new) |
| Engine suite | 9 OK |
| Producer suite | 140 OK |
| Long fixtures (the r25 seal's `fixtures-long-2`, generator unchanged) | verified; manifest `060bd538…` equals the repository copy |
| Config, long profile, `stage-major-spec-long-r27.json` | `stage-major-config-long-r27.json` = `7f24e4c4e00a3a351f3abdce04a2c38cadab3d60f27d9a574372534cdfeae587`; 15 pinned scripts, 49 producer files |
| Plan, synthetic long pair | `stage-major-plan-long-r27.json` = `79b56098370d892deb50632f44cef829b9d6421aa3284c02375603a06023df60` |
| CPU-side validation of the synthetic long pair under that contract | `CPU_ONLY_VALIDATION_COMPLETE`, no differences; report `843e818e…`, guards `d65cea61…`, 21 guard records |

The first validation attempt was refused before anything was created: the new
`research-r27` directory had been made with `mkdir -p` and was `0755`, and the
entry requires a private parent for its output (`fresh private dir with private
parent: cpu-only-validation-long`). That is the entry working as designed
against an operator slip; the directory was made `0700` and the validation ran
as `cpu-only-validation-long-2`. Both transcripts are kept. No lock was held
around the validation (the entry takes the four locks itself); the GPU stayed at
0 MiB and 0 %; the clone stayed clean.

Validation figures (both arms, CPU phases only, GPU outputs as stand-ins; unit
wall of the child / cgroup memory peak with anon and file apart):

| Phase | stage-major | original-isolated |
| --- | --- | --- |
| cpu | 9.26 s, 945 MiB (anon 771, file 93) | 9.93 s, 794 MiB (anon 728, file 0) |
| prepare | 0.93 s, 135 MiB | 0.93 s, 136 MiB |
| stem_cpu | 6.34 s, 337 MiB | 6.29 s, 336 MiB |
| finalize | 1.69 s, 39 MiB | 1.68 s, 39 MiB |

Same magnitudes as the r25 seal on the same fixtures (cpu 9.08 / 10.08 s, 978 /
795 MiB). This is a warm-up pass, not a measurement: its scratch was cold and
no conclusion is drawn from the times.

## Not done, in order

1. Independent review of this delta together with the admission request for the
   first real-song batch.
2. After an admission: acquisition of the selected contents into a private
   source root, the CPU-side validation on them (warm-up), one paired run
   (stage-major, then original-isolated), an operator readback that also
   compares the candidate's payloads with the historical original-path
   payloads of the same contents, then evidence and a limited actual-result
   review.

## Draft of the experiment to be admitted (for the reviewer to amend)

- Contents: a small batch first — the three contents of #202, whose provider
  evidence is the most complete — then, only by a further admission, the six.
- Code: this branch at its reviewed head, with a config sealed on the V100 host
  under the long profile.
- Acquisition: by `stage_major_admitted_fetch.py` under the four-lock set, with
  the provider object stat'ed against the frozen private evidence before and
  after, the retrieved SHA256 equal to the admitted content hash, the MD5 equal
  to the provider's, the temporary download removed.
- Run: `stage_major_run.py run` for each arm, the entry holding the four public
  locks, three idle readings before each model phase, the sealed per-phase
  limits, the whole songs, nothing chunked or truncated.
- Evidence on the authorized host only; published: counts, total seconds,
  per-phase walls, anon and file peaks, temp disk, and equality verdicts.
- Whether an external provider-revision recheck is required for re-acquiring
  already admitted contents is the reviewer's decision. If it is, it is an
  Owner assistance task, because no tool here can perform it.
