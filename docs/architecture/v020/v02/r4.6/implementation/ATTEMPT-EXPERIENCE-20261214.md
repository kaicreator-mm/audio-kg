# R4.6 attempt-by-attempt experience backfill — 2026-12-14

Scope: from successor design/materialization through E04 increment 03, plus E05 admission preflight. Audited 4 pages of aliyun-sg job history back past the initial graph write, all 6 task/parent comment histories, four exact experience files, and 13 G1 terminal claim records. 61 identifiable unique Gateway job IDs; 11 not previously referenced by the checked task comments or four experience files (includes today's E05 preflight). Per-job status and wrapper exit are distinct from nested action/test success. Existing detailed experiment results remain authoritative; this index adds missing attempts and cross-links, not replacement evidence. Excludes unrelated projects; generic infrastructure operations without project identifiers, expired jobs, other connector calls not traceable from durable receipts cannot be guaranteed exhaustive; mark missing evidence UNKNOWN, never invent. No historical reruns or accepted product tree changes. Audit is not a new DAG node or qualification gate.

Exact experience assets: E01: 9d5d5a1b5872080b7ef1e7155a979a66bbc29ff0 @ 4be76495b121af6276cb226008258448fa68b129; E02: c9428b1716adf915e2f5a23d62d49491b7f6ec0c @ 4be76495b121af6276cb226008258448fa68b129; E03: e06019338aae662a4d0a2cbe21edfeb5c8e6e43c @ 4be76495b121af6276cb226008258448fa68b129; E04: bee78a96076599e566be5b3576ea35e53d925fda @ 5be6ea685423275daf9007b499a7dd30acc59661.

| Attempt ID | Lane | Status/exit | Existing evidence | Result/lesson |
|---|---|---|---|---|
| job_01M9QRK3NE00PKP384JFE3Q0HF | E00 | succeeded/0 | BACKFILLED | Initial root dependency probe showed empty edges before materialization; distinguish planned nodes from actual dependencies. |
| job_01M9QRM2B30072EQ66W2Y1WCNE | E00 | succeeded/? | #522/7672947181 | Native dependency write; use idempotent reconciliation after connector interruption, verify edges separately. |
| job_01M9QRMTBX00W8HMWACKAKZ09M | E00 | succeeded/? | #522/7672947181 | Readback 21 nodes/30 edges; check both directions and topology before dispatch. |
| job_01M9QRX3S600PYAT5QSQ4REJ43 | E00 | succeeded/? | #524/7673056276, #524/7674158207 | Reconcile predecessor 26/49 and successor 21/30; distinguish terminal claims from closed tasks. |
| job_01M9QRYAHD00PTC3KR598P9JPY | E00 | succeeded/0 | #524/7673056276 | Read exact live version refs and scope before migration; do not infer execution or rights. |
| job_01M9QRYS7Z001KKEMFXZ1763QT | E00 | succeeded/0 | #524/7673056276 | Read exact live version refs and scope before migration; do not infer execution or rights. |
| job_01M9QTY1H100RMC6S3E17F8ZPH | E00 | succeeded/0 | #524/7673552279, #524/7674158207 | Source-local ownership probe: no matching project process/unit; marker-limited snapshot, not arbitrary scheduler proof. |
| job_01M9QVWFRF00V46BW87YVRQKH1 | E00 | failed/255 | BACKFILLED | SSH 127.0.0.1 host-key verification failed before command; use established verified localhost alias, never disable host-key validation. |
| job_01M9QWJY8D003D8F8EBKK5H3K1 | E00 | succeeded/? | #524/7674021752, #524/7674158207 | 260/260 exact source path/blob matches, 50 unique paths; source presence does not establish runtime/rights. |
| job_01M9QWKBZG00DD6ZSYG5N62AH3 | E00 | succeeded/0 | #524/7674021752, #524/7674158207 | Source cron/timer check: no matching entries; do not touch other projects, preserve bounded uncertainty. |
| job_01M9QXE42600KKPAQ4AKDJKGFX | E00 | succeeded/0 | BACKFILLED | Search prior controller/admission/scheduler paths; reuse existing policy, do not infer enforcement from file names. |
| job_01M9QXEXMM00DM35MVF4653SQS | E00 | succeeded/? | #524/7674261963, #524/7674479708 | Fresh graph identical; avoid repeated accepted experiments; reconcile before activation. |
| job_01M9QXG1K5004X54HRR1P7YG9N | E00 | succeeded/0 | #524/7674261963, #524/7674479708 | Read disabled G1 ledger after handoff correction; explicit current-generation ownership before activation. |
| job_01M9QYFBEF002D0RRSQRMCT7Z2 | E00 | succeeded/0 | #524/7674522052 | Pre-activation exact ref readback; atomic non-force advancement with no pending claims. |
| job_01M9QZ8V4T002VVPD3QQ6AB2ER | E03 | succeeded/0 | #527/7674740228 | JIT R46-G1-E03-527-01: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9QZBAHC00PY1D4ZE3NS797F | E03 | failed/1 | #527/7674773980, #527/7675004648 | Jump host lacks NumPy; environment failure not DSP failure, use source venv or isolated temporary build. |
| job_01M9QZBV5Z001JVJ067Q2T372C | E03 | succeeded/0 | #527/7674773980 | 10/10 generated pitch control; preserve outside support; explicit targets and refuse wrong epochs. |
| job_01M9QZGGFB00DATJPHD81PP1T3 | E03 | succeeded/0 | #527/7674806186 | JIT R46-G1-E03-527-02: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9QZJNRX00QNHZ825EA0KMH6 | E03 | succeeded/? | #527/7674831901 | 8/8 waveform marks/vibrato; shared seed not independent truth; keep zero-crossing measurement. |
| job_01M9QZNR28008PQ28B43T4QWH7 | E03 | succeeded/0 | #527/7674851510 | JIT R46-G1-E03-527-03: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9QZRHBG00TSFK1VMSZK52P0 | E03 | succeeded/? | #527/7674883586 | 8/8 fractional pitch and dynamic envelope; bounded gain and worst local drift, not real formant truth. |
| job_01M9QZYCT600KNWJ8D4HVEA2JQ | E03 | succeeded/0 | #527/7674924418 | JIT R46-G1-E03-527-04: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9QZZ56H00YZ29Q8VN671M8T | E03 | succeeded/0 | #527/7675004648, #522/7675005192 | Installed FFmpeg filter available, standalone Rubber Band absent; use installed implementation without downloads. |
| job_01M9R00SHM00NZ5PVF1VY103YJ | E03 | succeeded/? | #527/7674955655, #527/7675004648 | 33/33 cumulative, four exact-length Rubber Band cases; final waveform guard, challenger not automatically promoted. |
| job_01M9R0BY2700XTRYG4BZHNQGTE | E03 | succeeded/0 | BACKFILLED | Pre-merge exact base/head clean; statusCheckRollup absent, rely on actual test evidence not invented CI. |
| job_01M9R0DC2H000FAQPNV0NV874Y | E03 | succeeded/0 | #527/7675047439 | Exact post-merge tree equals accepted head; inherit tests, no redundant run. |
| job_01M9R0EBVK005YCND2N8YQASS1 | E02 | succeeded/0 | #526/7675059198 | JIT R46-G1-E02-526-01: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9R0GBTX00SNRT4526HJHVR4 | E02 | succeeded/0 | #526/7675082705, #526/7676949090 | 12/12 multi-guide relative expression; preserve target center, reject overlap conflict and uncovered grid. |
| job_01M9R6W0RB00NPBW8CFGBCSRCB | E02 | succeeded/0 | #526/7676804437 | JIT R46-G1-E02-526-02: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9R6YD0Q00ABBQSGTFATW4XY | E02 | failed/1 | #526/7676841626, #526/7676949090 | 21/22, 508.407-sample fit residual exceeds 480; refine local edges without relaxing threshold. |
| job_01M9R6ZJDT00X1ASCTCDEFW46P | E02 | succeeded/0 | #526/7676841626, #526/7676949090 | 22/22, fit residual .645473 samples; bounded affine mapping separates clock drift from wrong notes/versions. |
| job_01M9R99FQ500HEGRYV0KXC256N | E02 | succeeded/0 | BACKFILLED | Pre-merge exact base/head clean; actual regression distinct from absent check rollup. |
| job_01M9R9AK0Q00MZW3H4KSMGYTB7 | E02 | succeeded/0 | #526/7677464695 | Exact post-merge tree equals accepted head; inherit tests, no redundant run. |
| job_01M9R9B8XP007RAGRBZ182CJTH | E01 | succeeded/0 | BACKFILLED | Locate existing observation, pitch, separation and beat modules by tree; reuse exact sources instead of duplicate DSP. |
| job_01M9R9BYF500S47CEMZGW3N67D | E01 | succeeded/0 | #525/7677482440 | JIT R46-G1-E01-525-01: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9R9E1E5000911BJG0TQK74D | E01 | failed/255 | #525/7677518360, #525/7679042755 | SSH banner timeout, no interpreter or test run; retain infrastructure negative. |
| job_01M9R9F1E200MMJWQ7TQFVM667 | E01 | succeeded/0 | #525/7677518360, #525/7679042755 | Wrapper exit0 but nested SSH255; no candidate venv; inspect nested status rather than wrapper success. |
| job_01M9R9N41200NCJVYQMKWJ0GY7 | E01 | succeeded/0 | #525/7677564281, #525/7677579196 | Network restored, Python3.13.18 NumPy2.3.5; retry exact test, no infrastructure changes. |
| job_01M9R9NMJ600JHKXM9Q1T1DG0B | E01 | succeeded/0 | #525/7677564281 | JIT R46-G1-E01-525-02: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9R9PM2P00J386YG0TZWF1ZK | E01 | succeeded/0 | #525/7677579196, #525/7679042755 | 8/8, leakage .35 measured .349999996; closure is not purity. |
| job_01M9RDRMQK00FN8BHZEMM5R9AT | E01 | succeeded/0 | #525/7678706528 | JIT R46-G1-E01-525-03: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9RDTMHA00B2ZA2GND6X8ZDK | E01 | failed/255 | #525/7678808279, #525/7679042755 | Source connection timeout before execution; avoid calling it DSP failure. |
| job_01M9RDVP2Q00A5WR7ADYACW302 | E01 | failed/? | #525/7678808279, #525/7679042755 | Bounded source retry timeout; pivot to isolated CPU temporary build. |
| job_01M9RDWFRD002C2AAC8VZX8RHE | E01 | succeeded/0 | E01-EXPERIENCE.md | Jump host Python has no usable NumPy cache/system package; isolated pinned wheel installation, no system mutation. |
| job_01M9RDWZCS00E0ECXQB1GV6GH9 | E01 | succeeded/0 | BACKFILLED | Compressed eleven-source payload generated as potential transfer fallback; no tests executed by this attempt; abandoned in favor of verified temporary CPU build, no need to reproduce payload. |
| job_01M9RDY0FY00NW2VQ1QFPWXT7W | E01 | failed/1 | #525/7678808279, #525/7679042755 | 14/15, endpoint shifted 240 samples by 10ms grid; retain unchanged test and refine 5ms grid. |
| job_01M9RDZYRW00AB0NBPGA5ZPHSV | E01 | succeeded/0 | #525/7678808279, #525/7679042755 | 15/15, 120BPM six pulse candidates, four note candidates/360 marks; linguistic unknown stays protected. |
| job_01M9RE3GNJ004VFRSQC2Y1ZDQW | E01 | succeeded/0 | BACKFILLED | Locate retained Demucs implementation and receipt evidence; inherit historical limited evidence rather than re-infer model. |
| job_01M9RE4CPN002QKQMFQMSD2EBN | E01 | succeeded/0 | #525/7678851976 | JIT R46-G1-E01-525-04: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9RE6VNC000CJZWS5QJ9QZ3N | E01 | succeeded/0 | #525/7678911383, #525/7679042755 | 21/21, native 35280 -> 38400 analysis samples, exact rational clock mapping; generated fixture interface not model inference. |
| job_01M9RERPXK001FQYPZYA12NWD4 | E01 | succeeded/0 | BACKFILLED | Pre-merge exact base/head and PR finite scope readback; current E04 dependency verified. |
| job_01M9RESGAH0015Q9S63VC51C6G | E01 | succeeded/0 | #525/7679068719 | Exact post-merge tree equals accepted head; inherit tests, no redundant run. |
| job_01M9RETDKQ00KS47ZQ4XQGQKPG | E04 | succeeded/0 | #528/7679080602 | JIT R46-G1-E04-528-01: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9REWHR200DQ76TMS0Q70VDY | E04 | succeeded/0 | #528/7679106659 | 8/8, local envelope proxy .834→.662dB; preserve target F0 and protected samples. |
| job_01M9REZQRE00ZMK8760ZPRPQFR | E04 | succeeded/0 | BACKFILLED | Locate C01/B02 event/formant/timbre implementation by exact tree; reuse classifiers and rendering. |
| job_01M9RF0BVE00RAWHD6PJTNZAB2 | E04 | succeeded/0 | #528/7679129830 | JIT R46-G1-E04-528-02: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9RF2JG1008Y3ZDW2SF4GYBQ | E04 | failed/1 | #528/7679179648 | Initial event tests one failure/one error; narrow-band fixture did not satisfy intended breath/ambiguity predicate. Do not claim general classifier; correct fixture and retain thresholds. |
| job_01M9RF4W8B00NTDZ91DR7AQAFX | E04 | succeeded/0 | #528/7679179648 | 17/17 after broadband fixture and explicit predicate checks; production code unchanged, bounded event reduction 5.713/5.939/5.731dB. |
| job_01M9RFHS5E00XY18Z4ASKAK4Z6 | E04 | succeeded/0 | #528/7679272190 | JIT R46-G1-E04-528-03: exact version/task/authority and native dependency readback; fresh reservation before side effects. |
| job_01M9RFM53Q00EHPYDSSBP1N7HM | E04 | succeeded/0 | #528/7679304120 | 25/25, contrast error 6.407→4.797dB; preserve legitimate reference contrast, not full correction or real register truth. |
| job_01M9RG4AS5003KTTK5Y2MGJ2YV | E05 | succeeded/0 | BACKFILLED | Current E05 exact-base dependency/authority readback; E04 draft review outstanding, independent lane eligible. |

## Non-Gateway attempts and decision failures
- #522/7672531719 initial 21-node successor design; #522/7672567802 HOLD 2P1/1P2 (private recipe authorization, prospective formal lock, finite no-route disposition); #522/7672696962 corrected and expanded 30 algorithm groups; #522/7672867200 focused acceptance. Lesson: freeze selection/rights before effects and preserve negative or no-route termination; do not redesign accepted scope.
- #522/7672927262 connector batch interruption during issue creation; reconciled live titles and created only missing issues. Lesson: retry by idempotent identity, not blind repetition.
- #524/7673056276 seven ZIPs checked CRC/hash, 20 standalone files/31 unique Python hashes; archived private candidate code only. No qualification by inventory. #524/7674158207 HOLD single-controller handoff P1, correction #524/7674261963 and focused acceptance #524/7674479708, activation #524/7674522052. Lesson: separate control ref and exact CAS, distinguish observed resource ownership from enforcement.
- E03 #527/7675004648 accepted, integration #527/7675047439. E02 #526/7676949090 accepted with metadata P2 correction before integration #526/7677464695. E01 #525/7679042755 accepted and #525/7679068719 integrated. Lesson: cumulative PR summary must match final subject; exact-tree integration inherits executed tests; no fake real route qualification.
- E04 #528/7679304120 review requested, no independent verdict yet. Do not close or infer acceptance.

## Continuing attempt recording rule (Owner request)
For each substantive algorithm variant, test, failed execution/retry, rejected candidate, dependency/runtime probe, discarded path and review finding, record: attempt ID/claim, exact source/runtime/input scope, hypothesis and change, actual outcome and metrics or reason NOT_RUN, failure category, cost/resource release, reusable lesson and next disposition. Record negative cases and superseded attempts even when the final result passes; distinguish data/fixture defects, infrastructure failures, algorithm failures, and qualification limitations. Reuse existing source and historical evidence rather than repeat work. At each task receipt append an attempt table or link to original evidence with explicit new lesson; do not turn this into an extra approval gate. For infrastructure/readback with no novel algorithm lesson, a concise one-line indexed record suffices. Do not claim complete recall of expired or unattributable logs. The authoritative control branch houses cross-node index; per-task experience remains in product task branches; append rather than rewrite accepted evidence.
