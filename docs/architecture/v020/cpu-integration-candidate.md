# Bounded CPU integration candidate — shared decode and features (v0.2.0 A2 R9, #208)

Status: CANDIDATE IMPLEMENTATION, not production adoption. The default producer
(`unified.py`, `features.py`, `acoustic.py`, `SHA256SUMS` 9d022832…) is unchanged
and remains the only production path. Admitted by #216/7286332930
(C_EXPLICIT_CPU_INTEGRATION_READINESS=ACCEPT_SCOPED, CPU_INTEGRATION_CANDIDATE_IMPLEMENTATION=YES_BOUNDED,
PRODUCTION_ADOPTION=NO). Nothing here is enabled by default.

## Chain

    SourceSnapshot -> DecodeContext -> SharedFeatureContext
        -> AcousticAnalysis / HarmonyAnalysis / ProductionAnalysis
        -> ValidatedObservation -> AtomicStagePublication

Package `pipelines/music-analysis/shared_pipeline/` (seven modules). Opt-in CLI:

    python -m shared_pipeline.candidate --root ROOT --db DB --source-id ID --source PATH \
        --expected-sha SHA256 --profile profiles/my.json --pins pins.json [--day D] [--out receipt.json]
    python -m shared_pipeline.candidate ... --verify-only        # ledger replay, no decode

No legacy fallback exists in the candidate: any failure exits non-zero, leaves
no completion row and is reported in the receipt with a stable code.

## Identity chain (every stage binds all of these)

| Identity | Binds | Where |
|---|---|---|
| Runtime | producer `SHA256SUMS` digest + every listed file re-hashed; candidate sources; interpreter path/SHA256/version; CPU packages (version + installed `RECORD` SHA256); FFmpeg and FFprobe path/SHA256/version | `runtime.py`, rebuilt and compared at end of track (`RUNTIME_DRIFT`) |
| Recipe | exact FFmpeg argument order of the producer with `-t 120` instead of 600, stream `0:a:0`, mono `-ac 1 -ar 22050 f32le`, stereo `-ac 2` | `contracts.RECIPE` |
| Plan | profile digest, runtime identity, recipe, candidate code digest, stage list, external limits | `candidate.build_plan` |
| Context | plan, content SHA256, source size, probed stream metadata, exact container frame count when available | per source |
| Stage | plan, context, stage name, candidate code, inputs (CPU packages, FFmpeg version) | `publication.stage_identity` |
| Payload | canonical JSON SHA256 (sorted keys, no NaN) | receipt / ledger |

The ledger keeps the producer's table layout and reuses `knowledge_consumption.integrity`
unchanged (binding digests, original write receipts, cross-source checks), so one
verifier can replay both paths after a future adoption. In this candidate the ledger
is a separate private SQLite file; the producer database is never read or written.

## Bounds (enforced before or during the work, not checked afterwards)

- Source: regular file, `0 < size <= 64 MiB`, copied once into a private immutable
  snapshot (0400); SHA256 taken while copying, compared to the expected pin when
  given; original size/mtime/inode and content re-verified after analysis.
- Probe: `0.5 s <= duration <= 120 s` (candidate scope; the producer allows 600 s).
- Decode: FFmpeg gets `-t 120` (mono and stereo); the reader buffers at most
  `120 s * 22050 * 4 B * channels` plus one slack frame and kills the decoder on
  overflow; 120 s decoder timeout; process-group kill on timeout. If the decode
  stops exactly at the cap, the source is accepted only when the container
  exposes an exact sample count that ends at or before 120 s (PCM/FLAC); lossy
  containers at the exact cap are rejected as `DURATION_BOUNDARY_AMBIGUOUS`
  instead of publishing a possibly truncated analysis.
- Retained arrays: 96 MiB budget of immutable bytes-backed arrays (`pcm`,
  `spectrum`, `chroma`, `onset`, `centroid`, stereo PCM); C/F layout preserved.
- External: the CLI is run inside a transient systemd unit
  (`tools/music-analysis/bounded_unit.sh` or the shared lease) with `MemoryMax`,
  `MemorySwapMax=0`, `TasksMax`, `RuntimeMaxSec`, `KillMode=control-group`; thread
  counts pinned to 1 by the environment. The receipt records process `ru_maxrss`,
  the unit's `MemoryPeak` and `TasksMax`.

## Semantics preserved

`analyses.py` copies every equation, threshold, rounding and output key of the
pinned `acoustic.measure`, `features.basic`, `features.harmonic_structure` and
`features.production`; only input access differs: one mono decode instead of
four, one |STFT|/chroma, one onset envelope and one spectral centroid instead of
two each. The stereo decode stays separate (production stereo proxies). Internal
MFCC/onset transforms are not claimed eliminated. Consumers receive read-only
arrays; writing raises. Nothing is shared across sources or plans.

Validation is the production validator, unmodified: `kr.validate_observation`
plus `kr.observation.validate_cross` for every stage, before publication and
again on every replay.

## Verification (synthetic only, on the qualified V100 CPU runtime)

- `tools/music-analysis/shared_differential.py` — deterministic fixtures
  (WAV/MP3/FLAC/OGG/M4A; mono/stereo; 8–96 kHz; silence, noise, tone, music-like
  mixture, anti-phase, clipped, 24-bit, float with inf; 0.3 s, 0.6 s, 119 s,
  120 s exact, 121 s, 600 s; empty, non-audio, random bytes, truncated). Each
  arm runs in its own transient unit under identical limits; warm-up plus
  measured alternating rounds; complete canonical outputs compared by SHA256.
- `tools/music-analysis/shared_lifecycle.py` — fresh run, replay, SIGKILL after
  the first stage and recovery, exception after the second stage, runtime drift,
  wrong runtime pin, source drift (stat and content), expected-content mismatch,
  ledger tamper (payload, write receipt), source rebinding, content-addressed
  reuse, plan separation, array immutability and layout.
- `tools/music-analysis/shared_hardlimits.py` — reference peaks, `RuntimeMaxSec`
  far below the real duration, `MemoryMax` far below the peak (candidate and
  baseline), tight `TasksMax`.
- `pipelines/music-analysis/test_shared_pipeline.py` — ledger identity, atomic
  publication, completion conflicts, recipe argument order, decoder cap/timeout,
  snapshot bounds and drift.

Results are recorded in `a2-workstreams-206-209.md` (R9) and on #208 with exact
HEAD/TREE; no real song, no quality claim, no full-pipeline speedup claim.
