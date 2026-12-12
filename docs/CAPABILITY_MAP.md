# R03.02 — Compiler capability coverage v1
Status: design map, not a runtime capability registry or production approval. Contract schema version 1.0, Git blob `f3836fe0b7ed47614dc6e9ac8900499531a220c5`. The machine-readable source of the mapping is [capability-map-v1.json](../config/capability-map-v1.json). All 35 enum/variant values in the accepted schema are mapped. A candidate API is a documented implementation route; it does not imply execution, correctness or approval.

## First candidate and dispatch boundary
The math-2d candidate is Manim Community 0.22.1, Cairo, Python 3.12, with NumPy, native Cairo/Pango, FFmpeg and reviewed local fonts. Use the archived development lock and R01.02/R02.02 evidence, not a fresh unpinned installation. The actual prior Linux probe and two motion studies are evidence of narrow development feasibility only. Windows, commercial clearance and comprehensive operation qualification remain pending. No approved profiles exist. Source anchors are pinned to Manim commit 16ea443e2a5f1d79db0a721161411ce916d6e733 and blob identities in the JSON catalog. Each candidate must pass the relevant A gates on the actual runtime before registration as approved. No external generated code, arbitrary import, package name, command, callable or network URL from a model. All executables, libraries, fonts and allowed functions are trusted configuration.

## Complete contract mapping
### object
| Contract value | Candidate API / verifier | Required constraints | Acceptance |
|---|---|---|---|
| `circle` | Circle(radius=r); move_to(center) | Finite positive radius; native 3-vector z=0; set absolute transforms from base geometry. | A03,A07,A08 |
| `rect` | Rectangle(width=w,height=h); move_to(center) | Finite positive dimensions; immutable base geometry. | A03,A07,A08 |
| `line` | Line(start,end) | Distinct endpoints in local logical coordinates; reject zero-length line. | A03,A07 |
| `polyline` | VMobject().set_points_as_corners(points) | At least two distinct points; points local to object origin; reject degenerate path. | A03,A07 |
| `text` | Text(text, font=trusted_family, disable_ligatures=...) | Font ID resolves to verified local font and family; font size in logical/pixel mapping calibrated; plain text only, no MarkupText or TeX; block missing font; alignment via measured bbox. | A08,A18 |
| `axes` | Axes(x_range=[min,max,step], y_range=[min,max,step], x_length=..., y_length=...) ; c2p | Trusted style sets lengths/tick budget; finite bounded ranges; reject excessive ticks; separate logical positions from numeric data coordinates. | A03,A09 |
| `curve` | VMobject().set_points_as_corners(sampled_points) | Sampled points only; no arbitrary callable/function string; no smoothing that changes numeric meaning. | A07,A09 |
| `group` | VGroup(*resolved_children) | Acyclic, one parent, deterministic order. Define local-to-world transforms; candidate subset excludes group/descendant concurrent transforms and relation endpoints inside transformed groups until qualified. | A03,A07 |

### event
| Contract value | Candidate API / verifier | Required constraints | Acceptance |
|---|---|---|---|
| `create` | Create(obj,run_time=n/30,rate_func=trusted_easing) | Only path-bearing leaf VMobject initial reveal; text/group/axes creation unsupported until qualified. No simultaneous visibility write. Exact boundary lifecycle. | A03,A07,A11 |
| `fade` | VMobject.set_opacity from explicit start/end values; FadeIn/FadeOut only where lifecycle matches | Opacity interpolation must preserve base style alpha; object ID remains registered even when invisible. Group fade plus child visibility writes unsupported. | A03,A07,A17 |
| `move` | Mobject.move_to(absolute_position) | Evaluate position from endpoints per frame; no cumulative shift; reject relation-owned position or conflicting ancestor transform. | A03,A07 |
| `rotate` | Rotate or Mobject.rotate(angle,about_point=trusted_pivot) | Radians, z axis, pivot object center; reconstruct from immutable base and absolute angle, not incremental rotation; reject conflicting relation/group semantics. | A03,A07 |
| `scale` | Mobject.scale(factor,about_point=trusted_pivot) | Absolute positive scale; ratio against baseline, not repeated cumulative scaling; geometry and stroke scaling policy explicit. | A03,A07 |
| `style` | VMobject.set_fill / set_stroke | Resolved style defaults, interpolate explicit colors/width; unsupported gradient, missing style semantics, cross-family changes block; no visual replacement. | A03,A07,A17 |
| `morph` | Transform(source,target.copy(),run_time=n/30) | Candidate only leaf circle/rect/path pairs with validated topology and no relation/group involvement; retain source ID; destination is a template geometry snapshot, not second active visible instance; block ambiguous target lifecycle. | A03,A07 |
| `animate_variable` | ValueTracker.set_value or trusted absolute frame sampler | Only referenced bounded variables, start/end values continuous or explicit transition; owning-object updater dependency order; no arbitrary callback. | A03,A07,A09 |
| `camera_pan` | MovingCameraScene.camera.frame.move_to | Animated camera only; absolute world center; shared pan+zoom combined by trusted frame state, not conflicting animate calls; screen captions separate. | A08,A17,A21 |
| `camera_zoom` | MovingCameraScene.camera.frame.scale or set_width from base width/zoom | Zoom positive; maintain 9:16; zoom>1 narrows world width; reject unsupported camera composition; sample screen coordinates. | A08,A17,A21 |

### relation
| Contract value | Candidate API / verifier | Required constraints | Acceptance |
|---|---|---|---|
| `orbit` | math.sin/cos + ValueTracker + owning-object move_to | Center plus r*[cos(theta),sin(theta)]; evaluate dependency DAG in world space, leaf endpoints only; no physics claim; no relation position collision. | A03,A07,A09 |
| `follow_path` | VMobject.set_points_as_corners; Mobject.move_to(trusted arc-length sample) | Progress [0,1]; deterministic piecewise-linear arc length including transformed world points; nonzero length; MoveAlongPath not used unless parameterization proven equivalent. No group/animated-path ambiguity until tested. | A03,A07,A09 |

### camera
| Contract value | Candidate API / verifier | Required constraints | Acceptance |
|---|---|---|---|
| `fixed` | Scene + fixed logical frame | Default center/zoom only unless fixed transformed frame qualified; forbid camera events. | A08 |
| `animated` | MovingCameraScene; camera.frame | Pan/zoom only; no 3D rotation; measured moving-camera budget. | A08,A21 |

### easing
| Contract value | Candidate API / verifier | Required constraints | Acceptance |
|---|---|---|---|
| `linear` | alpha | alpha=clamp((f-start)/(end-start),0,1); end state carried, not extra frame. | A03,A11 |
| `smooth` | alpha*alpha*(3-2*alpha) (trusted compiler cubic) | Explicit cubic smoothstep; not Manim smooth logistic; adapter consumes sampled values or matching trusted rate_func. | A03,A11 |
| `ease_in` | ease_in_quad(alpha) = alpha**2 | No model-selected function; fixed quadratic. | A03,A11 |
| `ease_out` | ease_out_quad(alpha) = 1-(1-alpha)**2 | No model-selected function; fixed quadratic. | A03,A11 |

### expected_motion
| Contract value | Candidate API / verifier | Required constraints | Acceptance |
|---|---|---|---|
| `orbit` | Independent verifier: world centroid relative to center and expected angle | Declaration is a quality assertion, not executable action. Reject unsupported or absent intended motion; allow justified holds only with explicit review. | A07,A17 |
| `path` | Independent verifier: centroid vs cumulative arc-length oracle | Declaration is a quality assertion, not executable action. Reject unsupported or absent intended motion; allow justified holds only with explicit review. | A07,A17 |
| `move` | Independent verifier: absolute centroid trajectory | Declaration is a quality assertion, not executable action. Reject unsupported or absent intended motion; allow justified holds only with explicit review. | A07,A17 |
| `rotate` | Independent verifier: orientation of asymmetric geometry | Declaration is a quality assertion, not executable action. Reject unsupported or absent intended motion; allow justified holds only with explicit review. | A07,A17 |
| `scale` | Independent verifier: bbox/area against expected scale | Declaration is a quality assertion, not executable action. Reject unsupported or absent intended motion; allow justified holds only with explicit review. | A07,A17 |
| `morph` | Independent verifier: outline and area checkpoints plus identity | Declaration is a quality assertion, not executable action. Reject unsupported or absent intended motion; allow justified holds only with explicit review. | A07,A17 |
| `style` | Independent verifier: fill/stroke region samples, not only pixel difference | Declaration is a quality assertion, not executable action. Reject unsupported or absent intended motion; allow justified holds only with explicit review. | A07,A17 |
| `graph` | Independent verifier: numeric sample vs pixel-space projection | Declaration is a quality assertion, not executable action. Reject unsupported or absent intended motion; allow justified holds only with explicit review. | A07,A17 |
| `camera` | Independent verifier: screen-space projection of fixed target | Declaration is a quality assertion, not executable action. Reject unsupported or absent intended motion; allow justified holds only with explicit review. | A07,A17 |

## Compiler rules (implementation in N01.02/N01.03)
1. Parse and validate the frozen contract. Derive required capabilities from every object, event, relation, camera, easing, and declared motion assertion. Require the declared set to cover the derived set, and reject unknown capability identifiers. Claims remain private; no executable fields.
2. Resolve defaults from trusted style and profile data. Stable IDs never change through a morph. Convert logical x/y to z=0 vectors; reconstruct absolute transforms from immutable base geometry. Convert radians and integer frame spans without guessing duration. The frame grid is authoritative; trusted easing functions sample values at frame boundaries. Terminal state carries to the next event, not an extra rendered frame.
3. Select an approved profile that covers the entire scene, platform, lock, prerequisites, feature combinations, and approved budget. If no profile qualifies, stop with a structured reason (unsupported=3, dependency=4, budget=5). A development-only probe requires explicit authorization and cannot mark production approved. Trusted priority then profile ID breaks ties. Do not silently use a different engine, omit actions, replace motion with a still, or install more packages.
4. Derive world transforms and apply dependency DAG ordering. Until tested, block ambiguous composition: simultaneous group/descendant transforms; relation endpoints in transformed groups; animated path geometry with ambiguous progress mapping; overlapping property writes; ambiguous morph target lifecycle. A schema-valid job is not necessarily supported.
5. Verify worker result identity, frame count, actual artifact bytes, and numerical/visual oracles. Expected motion is an assertion, not a second animation. A static image with changing text is not sufficient evidence of the requested motion.

## Safe local transformations versus new extension
The only planned local rewrites preserve meaning and are independently checked: explicit defaults, unit conversion, deterministic graph ordering, absolute state sampling, stable sorting, lowering polyline/curve points to VMobject paths, and fixed easing evaluation. Do not reinterpret unknown operations or approximate a scientific relationship without a declared tolerance and oracle. Any rewrite that changes semantics requires review and a versioned contract change.

Equations/ODE/rigid-body physics are **unsupported in v1**, not silently treated as ordinary shapes. Future typed AST nodes (literal, var, add, mul, div, sin, cos) use trusted constructors and bounded recursion, node counts, numeric range and sample budgets. Division by zero/nonfinite values are failures. SymPy string sympify/parse_expr, eval, raw TeX and arbitrary imports are prohibited; equation typography needs a separately vetted path. SciPy solve_ivp is a candidate for typed ODE with trusted RHS and frame-grid t_eval; require solver success, units, finite values, tolerance and independent oracle. Pymunk Space.step with fixed 1/120 s substeps is a candidate for rigid-body physics; require bounded bodies/contact work, documented units, deterministic initialization and numeric tolerance. No physics solver or optional dependency is approved or installed by this task. References: [SymPy](https://docs.sympy.org/latest/modules/core.html), [SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html), [Pymunk](https://www.pymunk.org/en/7.2.0/pymunk.html).

Other engines (Pycairo, Matplotlib, Skia, Blender, ManimGL, PyVista, ModernGL) remain deferred research candidates from ENGINE_PLAYBOOK. They must get separate locks and real feature-specific probes before an adapter can advertise support. No 3D, image generation, TTS, publishing or additional profiles are enabled by this map.

## Evidence and next dependency
R03.02 acceptance is schema-to-map coverage, concrete candidate APIs, constraints and explicit fail-closed policy, not runtime execution. See docs/evidence/R03.02/report.json for actual coverage checks. Public next R04.01; integrated next C03.01 in the private repository, before the paired budget gates. Runtime registry N01.03 and optional adapters N07 remain unimplemented.
