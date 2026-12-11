# التنفيذ التفصيلي — المحرك العام (v1.0)
Status: PLAN ONLY; approved source for implementation order, not evidence of completed coding. Research base: [ANIMATION_ENGINE_RESEARCH.md](../research/ANIMATION_ENGINE_RESEARCH.md) at 1b1be71e81861d231d268ef1eccba9dc3d010719. PROJECT_SPEC remains normative for isolation and media goals. The designs below elaborate the research; they are new engineering decisions, not claims of measured compatibility. Private control plane owns provider, production data and publication. No secrets or real production inputs in this repo.
## Definition of success
Create original 15–20s continuous-motion pilot, then original 60–80s vertical science short, then diverse batch with autonomous capability selection, dependency setup, resume and quality checks. No fixed topic template, no arbitrary LLM Python, no paid service or scheduling by default. First use English (en-US) for narration and captions, architecture locale-ready. Develop/test locally or permitted CI; production on local/permitted runtime. Complete each gate with real artifact and evidence. No mandatory adoption of every candidate library. The previous project remains unchanged.
## Start here
Read AGENTS, PROJECT_STATE, ROADMAP, this plan, DESIGN_CONTRACTS, ACCEPTANCE, ENGINE_PLAYBOOK and task graph. Use task IDs below. Execute R01.01 first; no new API, no paid setup. R01–R04 apply to baseline only, deeper candidates evaluated at N07. Research and smoke tests are bounded, do not delay the real visual prototype. Tasks list is topological; parallel work only on disjoint files with agreed dependencies. N05 and N09 are private; public N06 renderer may be developed from synthetic jobs independent of live API, but integrated N06 gate requires private N05.
## Target repository layout (planned, not created yet)
```
animation-studio-next/
  pyproject.toml
  uv.lock                    # lightweight CLI/test lock
  schemas/v1/{scene,job,timeline,asset,result,error}.schema.json
  src/animation_studio/
    cli.py; contracts/; engines/; simulation/; assets/
    runtime/; audio/; timeline/; captions/; media/; quality/
  profiles/{math-2d,voice,physics-2d,scientific-3d,...}/
    pyproject.toml; uv.lock; system-requirements.json; profile.json
  config/{engines,budgets.example}.json
  examples/{contracts,research,pilots}/
  tests/{unit,contracts,integration,security,fixtures}/
  tools/{bootstrap.ps1,bootstrap.sh,probe_environment.py}
  docs/{plan,research,evidence,decisions}/
  .github/workflows/{ci,manual-smoke}.yml
```
Paths with braces are notation, not literal paths. Keep minimal core importable without optional dependencies. Work directories and media outside tracked source. Each engine is an adapter with controlled worker; core owns protocol and validation.
## Work packages (29)
### R01.01 — Baseline requirements and platform inventory
Depends on: none. Target: `docs/research/BASELINE_MATRIX.md`.
Implementation: Read pinned research §§3–16; inventory Windows/Linux Python, architecture, FFmpeg/Cairo/Pango/fonts, disk/RAM; verify upstream installation, licenses, compatible release metadata. Compare Python 3.11/3.12 or another supported version; choose only after evidence. Record URLs, dates, versions, hashes and unknowns. Limit initial scope to ManimCE/NumPy, FFmpeg, Pillow if needed, uv/venv; do not install all candidates.
Acceptance: Matrix includes separate OS rows, explicit candidate/blocked states, documented baseline choices; no unsupported compatibility claims.
Evidence: docs/evidence/R01.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### R01.02 — Reproducible pilot environment
Depends on: R01.01. Target: `profiles/math-2d/; tools/probe_environment.py`.
Implementation: Create minimal per-platform lock and system requirements, hash verification, setup dry-run; isolate environment. Install only on explicitly authorized local/CI development target within approved resources. Probe imports, ffmpeg/ffprobe, cairo, pango, font; record actual package versions and installed/temporary bytes. Record license of each required dependency and fonts.
Acceptance: Cold setup and 2-second real render evidence on first target, lock and probe logs; unsupported platform remains pending; no claim all platforms pass.
Evidence: docs/evidence/R01.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### R02.01 — Reference code and design study
Depends on: R01.01. Target: `docs/research/REFERENCE_PATTERNS.md`.
Implementation: Read actual source at pinned revisions of Manim, examples and selected reference projects; record functions/files, design patterns, licensing, observed failure modes, links. Compare code-driven continuous motion vs templates vs unrestricted generation. Study communities and issue versions. No copied noncommercial scenes.
Acceptance: At least 3 source-level examples and 3 relevant issue/limitations with versions or unknown; clean-room design decisions; distinguish verified from inferred.
Evidence: docs/evidence/R02.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### R02.02 — Minimal visual experiments
Depends on: R01.02, R02.01. Target: `examples/research/; docs/evidence/`.
Implementation: Create original 2–5s geometry transformation and continuous graph change; use existing shape/update APIs. Record scene spec, actual mp4, contact sheet, environment, cold/warm metrics and full review. Keep code disposable until contract stable.
Acceptance: Actual moving clips, not static slides; inspect frame sequence; no API; write lessons and resource limitations.
Evidence: docs/evidence/R02.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### R03.01 — Freeze shared protocol v1
Depends on: R02.01. Target: `schemas/; docs/CONTRACTS.md; examples/contracts/`.
Implementation: Implement JSON Schemas and typed models from DESIGN_CONTRACTS; pin schema versions; positive/negative fixtures. Define stable object IDs, units, half-open frame spans, capabilities, asset IDs, budgets, engine IO and error envelopes. Publish exact contract revision for private orchestrator.
Acceptance: Cross-repo contract fixtures and compatibility policy documented; no executable fields; reject malformed/unknown references.
Evidence: docs/evidence/R03.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### R03.02 — Compiler capability coverage
Depends on: R03.01. Target: `docs/CAPABILITY_MAP.md`.
Implementation: Map each allowed operation to concrete adapter API, dependencies and limitations. Define optional equation/physics extension rather than arbitrary strings or imports. Identify unsupported operations and safe local transformations.
Acceptance: Every v1 op maps to at least one candidate adapter or explicit unsupported state; no silent fallback.
Evidence: docs/evidence/R03.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### R04.01 — Acceptance and budget baseline
Depends on: R02.02, R03.02. Target: `docs/ACCEPTANCE.md; config/budgets.example.json`.
Implementation: Turn proposed gate catalog into measured pilot thresholds. Collect target resource ceiling and user approval; set bounds on wall time, RSS, free scratch, frame/object count, threads, request cost (private only). Decide first pilot target and evidence policy. No claims of calibrated metrics without real data.
Acceptance: Written approved budget for next render; pilot target measured; mandatory vs warning thresholds and human review clear.
Evidence: docs/evidence/R04.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N01.01 — Package and CLI skeleton
Depends on: R03.01, R04.01. Target: `pyproject.toml; src/animation_studio/cli.py; tests/unit/`.
Implementation: Create Python package, console entry astudio, doctor/validate/plan/render/resume/verify commands; typed exit codes; pathlib paths; config defaults; structured JSON logs; no network side effects at import. Set up lint/unit CI on explicit dev PRs, no secrets.
Acceptance: CLI help and validation run without heavy deps; unit CI passes; docs identify unimplemented commands; no fake render.
Evidence: docs/evidence/N01.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N01.02 — Semantic validator
Depends on: N01.01, R03.02. Target: `src/animation_studio/contracts/; tests/contracts/`.
Implementation: Validate JSON before creating output; reject duplicate keys, extra fields, NaN/Infinity, oversized docs, absolute/traversal paths, unknown IDs, cycles, overlapping writes, nonfinite geometry, invalid time/asset/capability/budget. Use typed operation dispatch; strict errors with JSON pointer.
Acceptance: Negative fixtures A01–A05; two structurally different valid scenes accepted; no topic-specific beat counts.
Evidence: docs/evidence/N01.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N01.03 — Registry, selection and preflight
Depends on: N01.02. Target: `src/animation_studio/engines/{registry,selector,preflight}.py`.
Implementation: Resolve required caps to approved profile/platform/budget, stable ordering and tie-break; candidates only permitted in explicit development probe. Check available resources and compatible locks; select one adapter per scene plus compute/asset dependencies. No model package names.
Acceptance: Same input yields same choice; unsupported or unapproved profile fail; budget insufficient blocks before render; no imports of unrelated engines.
Evidence: docs/evidence/N01.03/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N01.04 — Content-addressed run store
Depends on: N01.03. Target: `src/animation_studio/runtime/{store,locks,manifest}.py`.
Implementation: Create unique work dir, per-job cross-platform lock, staging/atomic replace, hash outputs, verify upstream hashes, manifest state, private log discipline. Implement DAG invalidation and crash recovery. Do not delete user data or retry external services.
Acceptance: Crash-injection tests; concurrent run exclusion; corrupt artifact rejected; unchanged dependency reuses checkpoint; changed scene invalidates only descendants.
Evidence: docs/evidence/N01.04/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N02.01 — Manim adapter and isolated worker
Depends on: N01.04, R01.02. Target: `src/animation_studio/engines/manim_ce/`.
Implementation: Compile validated objects/actions into Manim Scene via trusted handlers; no eval/exec; frame_width/frame_height and pixel aspect configured; worker with clean env, bounded timeout/process tree, controlled temp cwd; export exact segment and manifest. Use preview profile 540x960, final 1080x1920, 30fps.
Acceptance: Real segment from generic contract; exact frame count verified; no API; no untrusted code; failure typed and logs bounded.
Evidence: docs/evidence/N02.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N02.02 — Reusable visual operations
Depends on: N02.01. Target: `src/animation_studio/engines/manim_ce/{objects,actions,camera}.py`.
Implementation: Implement circle/rect/line/polyline/text/axes/curve/group; create/fade/move/rotate/scale/style/morph, tracker/path, camera pan/zoom; compile concurrent non-conflicting events to frame timeline. Preserve element identity, validate z-order and coordinate bounds. Add labelled math and physics illustrations only as generic fixtures.
Acceptance: Geometry, continuous function and orbit fixtures exercise distinct object graphs; no fixed topic templates; frame samples show intended changes.
Evidence: docs/evidence/N02.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N02.03 — First accepted 15–20 second animation
Depends on: N02.02. Target: `examples/pilots/; docs/evidence/N02/`.
Implementation: Choose original geometric proof or wave; 450–600 frames, first preview then final. Write visual goal, sources, motion ROI, expected states, contrast/safe zones, media hash; compare low/high resolution; review entire clip and resource report. If rejected, change only affected scene, not whole architecture.
Acceptance: Actual playable 1080×1920 30 CFR clip, intended semantic motion, complete review and rights evidence; no paid request; N02 gate.
Evidence: docs/evidence/N02.03/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N03.01 — Profile setup and cache automation
Depends on: N02.03. Target: `src/animation_studio/runtime/{profiles,setup,cache}.py; profiles/`.
Implementation: Given approved profile and target, verify system deps, lock digest, environment fingerprint, cache; install locked Python deps automatically only during setup, fail with exact actionable missing system requirements (or approved platform installer). Run worker with no sync/network where enforceable. Separate math/voice/3D profiles; reserve free disk and cleanup only owned caches.
Acceptance: Cold/warm/offline experiments, tampered lock fails, missing system dependency explicit, no human per-video library selection, no dynamic installs during render.
Evidence: docs/evidence/N03.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N03.02 — Platform portability
Depends on: N03.01. Target: `tools/bootstrap.ps1; tools/bootstrap.sh; docs/OPERATIONS.md`.
Implementation: Implement native Windows/Linux path/lock/process-tree/cancellation behavior; OS-specific system setup steps, no sudo by default; local CLI same interface as CI. Docker optional only after benchmark shows benefit, digest pinned; no mandatory GHCR.
Acceptance: Run minimal actual clip on Windows and Linux or mark target blocked; record resource differences and install instructions. No portability claim from mocks.
Evidence: docs/evidence/N03.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N04.01 — Voice model and TTS adapter
Depends on: N03.01. Target: `profiles/voice/; src/animation_studio/audio/tts.py`.
Implementation: Recheck Kokoro source and voice/model rights; lock tested CPU profile; compare ONNX only if needed. Generate real PCM WAV at model rate; resample deterministically to 48k mono, save exact hashes, timings, model/version/voice/seed. Preserve narration text and word IDs.
Acceptance: Real WAV and audible sample; duration/sample count checked, voice provenance status explicit; no fabricated word timings.
Evidence: docs/evidence/N04.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N04.02 — Audio-driven timeline
Depends on: N04.01, R03.01. Target: `src/animation_studio/timeline/{align,compile}.py`.
Implementation: Map anchor IDs to real word intervals; classify predicted vs independently aligned. Use monotonic sample indices, 1600 samples/frame at 48k/30, ceil total with bounded final silence; variable scene spans; resolve authored relative/word-linked timing before render. Fail if words missing or event span impossible. Optional alignment worker.
Acceptance: Repeated phrases resolved by IDs, not string search; monotonic/no overlap, frame counts exact; changed audio invalidates dependent scenes only.
Evidence: docs/evidence/N04.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N04.03 — Caption layout and quality
Depends on: N04.02. Target: `src/animation_studio/captions/; tests/captions/`.
Implementation: Phrase segmentation with punctuation, linguistic boundaries and measured font widths; two lines max initial profile; avoid stranded words; include all spoken words. Generate SRT/ASS and burn-in option, safe area, CPS/duration warnings; validate full audio-text matching and review on phone.
Acceptance: Fixture with long words, punctuation, repeated words, short cues; no clipping or omissions; all warnings resolved or explicitly reviewed; actual playback evidence.
Evidence: docs/evidence/N04.03/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N04.04 — Narrated scene proof
Depends on: N04.03, N02.03. Target: `examples/pilots/narrated/; docs/evidence/N04/`.
Implementation: Create original 15–20s narration with synchronized scene; compile timeline before rendering, export captions, evaluate anchor events against actual audio. No Gemini required.
Acceptance: Real WAV+video, phrase captions, reviewed speech timing and visual match; rights/limitations explicit.
Evidence: docs/evidence/N04.04/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N06.01 — Assembly and media validator
Depends on: N04.04. Target: `src/animation_studio/media/{ffmpeg,probe,verify}.py`.
Implementation: Use explicit FFmpeg argv, no shell; normalize each segment geometry/FPS/pix_fmt/SAR; validate durations before concat; align 48k mono samples, two-pass loudness where applicable, encode H264/yuv420p/AAC. Verify decoded frames, CFR PTS, duration, stream alignment, actual AAC LUFS/peak, full decode. Avoid -shortest hiding truncation.
Acceptance: A13–A16 pass, deliberate corrupt/short/mismatched segment fails; one playable assembled fixture.
Evidence: docs/evidence/N06.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N06.02 — Visual quality and selective correction
Depends on: N06.01. Target: `src/animation_studio/quality/; src/animation_studio/runtime/dag.py`.
Implementation: Sample representative frames and planned motion intervals; compute object ROI motion and layout bounds, contrast, visible state changes; optional OpenCV optical flow; compare meaningful actions against expected changes, no aesthetic pass by metric alone. Produce contact sheet, timeline, issue IDs and affected scene list.
Acceptance: Detect frozen/occluded/overflow fixture and valid static explanatory hold; repair one scene preserves unrelated checkpoint hashes; no hidden rerender.
Evidence: docs/evidence/N06.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N06.03 — Full renderer integration contract
Depends on: N06.02. Target: `docs/evidence/N06/; tests/integration/`.
Implementation: Consume validated private job package locally (or synthetic public fixture); no secrets passed. Render fresh scene graph from generic data; output media/manifest/evidence; handoff to private control. Demonstrate 60–80s candidate; production gate resides private and requires N05.
Acceptance: Actual 1800–2400 frames and validated media, human review and manifest; no live/publish claim from fixture.
Evidence: docs/evidence/N06.03/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N07.01 — Physics/symbolic adapter extensions
Depends on: N06.03. Target: `profiles/physics-2d/; src/animation_studio/simulation/`.
Implementation: Evaluate SciPy solve_ivp, SymPy typed expressions, Pymunk fixed substeps, NetworkX/Shapely when needed. Store simulation arrays in versioned shape/unit/time format; verify expected solution or conservation within tolerance. Add renderer bindings to existing generic ops.
Acceptance: Original pendulum/rigid-body or proof clip, numeric oracle, metrics and rights; approve each capability separately.
Evidence: docs/evidence/N07.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N07.02 — Images and alternative 2D adapters
Depends on: N06.03. Target: `profiles/vector-*/; src/animation_studio/engines/`.
Implementation: Compare Pillow/Pycairo/Skia/SVG/Matplotlib; optionally Pygame, Morpholib, ManimGL, ModernGL. Same test case, output geometry and motion, resource and quality metrics. No all-library requirement; adopt only measurable capability gain.
Acceptance: Per candidate approved/rejected/deferred decision with reason, clip if approved, measured resources; no unsupported profile marked approved.
Evidence: docs/evidence/N07.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N07.03 — Scientific and cinematic 3D
Depends on: N07.01. Target: `profiles/scientific-3d/; profiles/cinematic-3d/`.
Implementation: Test PyVista/VTK offscreen and camera with real frames; Blender background bpy with explicit render settings and isolated bundled Python; VPython only if deterministic headless export proven. GPU availability preflight. Choose one needed 3D path first.
Acceptance: Original field or 3D cutaway clip, camera motion, scientific correctness, measured disk/RSS/time; rights; unsupported runtime remains blocked.
Evidence: docs/evidence/N07.03/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N07.04 — Optional generative media decision
Depends on: N07.02. Target: `docs/research/GENERATIVE_MEDIA_DECISION.md`.
Implementation: Review Diffusers/ComfyUI models, weights/licenses/VRAM, inference costs, privacy; only for non-evidentiary illustration. No installation or provider call unless authorized. Optional independent adapter with provenance and factual safeguards.
Acceptance: Document defer/reject/approve with real evidence if approved; never mandatory for baseline.
Evidence: docs/evidence/N07.04/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N08.01 — Portable batch worker
Depends on: N03.02, N06.03. Target: `src/animation_studio/runtime/batch.py; docs/OPERATIONS.md`.
Implementation: Bound worker concurrency to measured RAM/disk; durable queue via private orchestrator, resumable work dirs, stop/cancel and inspect. Local or approved self-hosted runtime, no GitHub hosted production. Recheck license/budget before each job; cleanup owned temp only.
Acceptance: Interrupted batch resumes without repeated finished scenes, no resource exceed, Windows/Linux real smoke, offline workers do not read secrets.
Evidence: docs/evidence/N08.01/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.

### N08.02 — Diverse renderer qualification
Depends on: N08.01, N07.01, N07.02, N07.03, N07.04. Target: `docs/evidence/N08/`.
Implementation: Run ten varied candidate plans with available approved capabilities in a private environment, include math/physics/science/data/3D if approved; report unsupported requests, visual novelty and resources. No requirement to use every library; no production data committed publicly.
Acceptance: Ten actual candidates verified under agreed scope, full outcomes including failures and human review; private orchestrator owns final acceptance; no public upload.
Evidence: docs/evidence/N08.02/report.json, test log and relevant artifact manifest; record actual command, environment, commit, hashes, failures and remaining unknowns. Update state only after evidence.
## Gate order
R01 baseline -> R02 reference & tiny render -> R03 protocol -> R04 measured criteria -> N01 foundation -> N02 actual pilot -> N03 automatic environments -> N04 synchronized narration -> N05 private director -> N06 integrated original video -> N07 capability expansion -> N08 portable batch -> N09 private publication. N07 optional research tasks can close as deferred with reason; approved production capability set is explicit. N08 must not claim 3D support unless approved. V1 acceptance requires integrated N06, not only N02. No external live requests or publication in this repository.
## Working method
One task / coherent commit or PR. Read actual head; never overwrite concurrent work. Write tests against contract and acceptance before or alongside implementation; run targeted tests first, then relevant regression, not expensive full pipeline for docs. Verify actual artifacts, not just exit code. Commit evidence and updated task status (redacted public metadata only); record NO_GO when mandatory checks fail. Don't change criteria just to pass. If blocked, preserve checkpoint and document exact blocker, reproduction, owner, next action. Never silently switch libraries, models, target or license. New ADR for incompatible contract, new dependency or provider/budget policy. No fake completed tasks.
