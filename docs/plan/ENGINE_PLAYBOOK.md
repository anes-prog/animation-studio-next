# ENGINE_PLAYBOOK — library selection, invocation and pitfalls
Candidate status until source/license/compatibility review and actual clip. This plan proposes API patterns from pinned research, not tested code. Use exact locked versions selected R01 or N07, not latest by assumption. Each adapter has profile.json with ID, caps, supported OS/arch/python, system deps, lock digest, binary/model/font digests, setup/worker entrypoint, estimated vs measured resource report, state candidate|approved|rejected|deferred and approval evidence. Setup separate from rendering; no auto-upgrades. User chooses budget once; worker selects profile automatically.
| Need | Library/API/CLI | Output and checks |
|---|---|---|
| 2D geometry, graph, transforms | ManimCE Circle/VMobject/VGroup/Axes, Transform/ValueTracker/add_updater/MoveAlongPath; trusted Scene subclass, manim render --renderer cairo -r 540,960 --fps 30 scenes/generated_worker.py JobScene (controlled paths; frame aspect 9:16). | segment.mp4 exact frames; update existing objects, avoid thousands of always_redraw, conflicting group actions; test 1080. |
| Vector/numeric | NumPy vectorized arrays with t=arange(n)/fps; finite dtype shape. | sampled arrays, fixed seed/time, no wall-clock time. |
| ODE | scipy.integrate.solve_ivp(t_eval,rtol,atol) | check success, units, oracle, finite and resampling. |
| Symbolic | sympy.diff/simplify/latex on trusted typed AST, no sympify arbitrary text | verified expression, vetted LaTeX, no shell escape. |
| Rigid body | pymunk.Space, Body, Shape, step(1/120) four substeps per 30fps frame; configure collisions/ground | time-indexed positions/angles, numeric tolerance and fixed step. |
| Graph/geometry helpers | NetworkX, Shapely only for supported graph/geometry tasks | deterministic layout seed, validated geometry. |
| Images | PIL.Image.new, ImageDraw.textbbox, compositing; PNG | measured text boxes, licensed fonts, no static template substitution. |
| Vector assets | cairo.ImageSurface / Context, cairosvg.svg2png with sanitized local SVG | pixel format/stride/alpha, no external refs. |
| High-performance custom 2D | skia.Surface, canvas draw, snapshot; Pygame Surface; Matplotlib Agg FuncAnimation/FFMpegWriter | streaming or compressed segments; update artists, compare equivalent clips. |
| Alternative vector | morpholib; ManimGL import manimlib (separate environment) | independent API/runtime/renderer tests, no CE/GL imports mix. |
| GPU/custom | ModernGL create_context(standalone=True,backend=egl) if supported by selected version | preflight GL context/CPU fallback cost, no assumed GPU. |
| Scientific 3D | pyvista.Plotter(off_screen=True), add_mesh/open_movie/write_frame/close; verify EGL/VTK | camera changes measured, offscreen platform evidence. |
| Cinematic 3D | blender --background --python trusted_worker.py; bpy scene render settings, explicit camera/lights/output, bundled Python | bound frames/time/particles, deterministic seed, no untrusted scripts. |
| Interactive 3D | VPython scene.capture study | defer until deterministic headless export. |
| TTS | Kokoro KPipeline(lang_code="a"), iterate results; local voice/model pin; ONNX alternative compare | actual WAV and word timing method; no commercial rights assumption. |
| Alignment | WhisperX optional isolated adapter; Manim Voiceover bookmarks as design reference | unknown words flagged, audio independent timeline. |
| Assembly | FFmpeg subprocess argv, ffprobe -v error -show_streams -show_format -of json, full decode ffmpeg -v error -i output.mp4 -f null -; loudnorm analysis | verify PTS/counts/codec/duration/loudness after encode; no -shortest mask. |
| Frame IO | PyAV/ImageIO optional, MoviePy 2 API (from moviepy import VideoFileClip) | close writers, avoid storing all frames, version-specific API. |
| Quality | OpenCV absdiff / optical flow, object ROI and bounds | movement ≠ meaning; human review. |
| Generative media | Diffusers/PyTorch/ComfyUI optional, separate weights/license/VRAM | non-evidentiary illustration, defer until approved. |
| Setup | uv sync --locked then uv run --no-sync python worker.py, or equivalent hashed venv; separate system deps | --no-sync is not network isolation. OS installer and privileges controlled, no model-controlled packages. |
## Standard adapter qualification
1. Read upstream exact version docs/license and source, capture revision and known limitations. 2. Lock Python/system/model assets separately; dry-run preflight. 3. Cold setup/probe within approved budget. 4. Render comparable 2–5s and actual 15–20s clip if approval requested. 5. Verify media, numerical semantics, motion, visual quality; record CPU/RSS/disk/time cold and warm. 6. Repeat on each supported target; approve only verified capabilities/platforms. 7. Add contract and security regression and ADR. 8. Update registry with evidence link, do not install other candidates. Fail/unsupported/defer explicitly. For new versions repeat relevant comparison, not blind upgrade.
## First original fixtures
Wave/geometry (N02), narrated example (N04), pendulum and proof (N07), 3D field/cutaway if approved. Use own primitive geometry and sourced facts, no copied channel graphics. Each clip's expected_motion declares object region and intended behavior. If actual visual result is poor, revise composition/primitive, do not add random libraries.
