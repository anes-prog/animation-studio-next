# ACCEPTANCE — gates and test catalog (planned)
Use evidence from actual commands. Mandatory tests relevant to scope must pass; NOT_RUN or UNKNOWN blocks that gate. Unit/mock != actual integration, offline fixture != live production; no promotion by count of green tests. Review full clips at normal speed; human reviewer signs artifact hash. Thresholds below are proposed initial policies, calibrate at R04 without hiding failures. Mandatory rights/safety/facts gates cannot be averaged.
| ID | Test and expected outcome |
|---|---|
| A01 | Reject duplicate JSON keys, unknown fields, NaN/Inf, invalid schema version and malformed/oversized payload before work. |
| A02 | Reject path traversal, symlink escapes, untrusted SVG/XML external refs, arbitrary code/commands/imports/expressions; worker cannot read test canary secret. |
| A03 | Reject duplicate/missing IDs, graph cycles, illegal group hierarchy, dangling refs, invalid geometry/time, conflicting writes; accept varying scene/event counts. |
| A04 | Registry deterministic for same inputs; unapproved/unavailable capability, platform or lock blocks; no static substitute. |
| A05 | Exceed measured disk/RAM/time/objects/frames budget -> fail before or terminate safely; clean only owned temp. |
| A06 | Per-profile lock/hash verified; tamper/missing system tool fails with diagnostic; cold/warm and offline setup measured. |
| A07 | Real animation of distinct plans, 15–20s, exact 450–600 frames, intended ROI motion and object relations verified; reject frozen substitute. |
| A08 | Correct preview and final 9:16 coordinate mapping, text and element bounds, safe zones, contrast; intentional overlap documented. |
| A09 | Scientific simulation numeric oracle/tolerance, units and solver success, stable seed and sample time; schematic visibly distinguished. |
| A10 | Actual TTS WAV, PCM sample count/rate/channels and hashes, voice/model rights, predicted vs aligned timing labelled. |
| A11 | Timeline integer frames/samples, scene boundaries and anchors, repeat-word IDs, no missing/overlap; final pad <=1599 samples except authored silence. |
| A12 | Captions preserve speech words, phrase breaks, max 2 lines initially, measured width, readability warnings (initial review target <=20 chars/s; calibrate), no stranded words/clipping; full listening. |
| A13 | Assembler rejects mismatched SAR/fps/size/PTS/codec or audio duration rather than hiding with -shortest; explicit normalization and expected counts. |
| A14 | Final 1080x1920, H264 yuv420p, SAR1:1, 30 CFR, AAC 48k mono, 60–80s 1800–2400 frames; no accidental extra/short frame. |
| A15 | Full ffmpeg decode succeeds, monotonically correct PTS/cadence, stream start and alignment verified; corrupt/truncated fixtures fail. |
| A16 | AAC decoded integrated -16 LUFS ±1 and true peak <=-1 dBTP; acoustic review catches clipping/pronunciation/unnatural timing. |
| A17 | Detect absent intended motion, overflow and occlusion; valid intentional holds allowed; actual full editorial playback, not only image differences. |
| A18 | All actually used assets/code-derived elements/voices/fonts/models traceable; commercial rights unknown -> no release. |
| A19 | Atomic checkpoint crash tests, lock contention, corrupt cache, cancellation; exact dependency invalidation; resume doesn't recompute unaffected scene. |
| A20 | Real Windows and Linux smoke on declared profiles, paths with spaces/non-ASCII; clean process cancellation and no Linux-only assumption. |
| A21 | Resource evidence peak sampled RSS with sampling method, scratch and installed bytes, CPU/wall time, actual counts, no fabricated zero. |
| A22 | Public repo/CI contains synthetic data only; private job runtime protected; no provider/publisher credentials or live calls in public worker. |
| A23 | Cross-repo fixture protocol version and renderer pin match; incompatible major rejected. |
| A24 | Ten distinct batch candidates; record failures, novelty, queue state, budget; no repeated completion/duplicate outputs. |
## Editorial E01–E09
E01 curiosity and clear educational hook; E02 speech intelligibility, natural pronunciation and pace; E03 caption meaning/readability/audio sync; E04 visual narrative and motion explain concept; E05 layout/contrast/readability on phone; E06 visual rhythm (long hold intentional, not forced motion); E07 claim-by-claim scientific source and numeric/schematic correctness; E08 rights; E09 memorable takeaway and distinct original design. Provisional rubric from research: scientific accuracy 20%, visual relevance 20%, meaningful motion 20%, design 15%, audio 10%, captions 10%, novelty 5%. Calibrate rubric R04; proposed candidate review threshold 80/100 AND all mandatory factual/rights/technical gates, no automatic aesthetic acceptance. For no-audio pilot omit audio/captions and normalize remaining rubric explicitly, not final. All final human checks require playback of actual MP4 hash and reviewer notes. No metric alone proves quality.
## Milestone gate map
R01 actual baseline probe and version/license evidence; R02 tiny clips + reference evidence; R03 A01–A03/A23 design fixtures; R04 budget and editorial baseline; N01 A01–A05/A19 unit/contract; N02 A07,A08,A18,A21 actual pilot; N03 A06,A20,A21 actual setup; N04 A10–A12 actual audio/video; N06 A13–A19,A21–A23 and E01–E09 integrated private candidate; N07 A09,A06,A07,A18,A21 per approved adapter; N08 A19,A20,A24 and private batch gate. Public fixture never stands for private N05/N09. Publication gate private.
## Resource policy
Before run: identify OS, arch, available RAM, CPU, free disk, GPU if needed, installed+download+scratch estimates, allowed wall time/thread count. Explicit positive ceilings in approved budget; no budget -> doctor/dry run only. Sample process-tree RSS and disk, stop before limit with safety margin; distinguish estimates from actual and report unknowns. Start one scene worker at a time, preview 540x960, stream/encode frames rather than keeping raw arrays. Research estimate 65s RGB 1080x1920 at 30fps ~12.13GB uncompressed, not final file. No paid services, no production on hosted CI, no unnecessary reruns. Pilot limits selected from target inventory; never assert user's machine meets them.
