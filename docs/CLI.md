# N01.01 — Python package and CLI foundation
Version 0.1.0. Python 3.12 reference development target; Python >=3.12 package metadata. Lightweight jsonschema dependency only; no Manim/FFmpeg setup, network, provider call, renderer or publisher at import or command execution. Installation may resolve the explicitly declared software dependencies; offline runtime requires those already installed.

## Commands
Install for development: `python -m pip install .` from checkout. After installation, `astudio --help` and `python -m animation_studio --version` work outside the source tree.
- `astudio doctor --profile math-2d --json`: read-only inventory, reports package versions and executable presence, not readiness or approval. Exit 0 means inventory succeeded.
- `astudio validate examples/contracts/orbit-v1.json`: checks frozen protocol plus [static semantic and budget validation](SEMANTIC_VALIDATION.md), canonical job SHA-256, declared capabilities and counts. Exit 0 does not imply runtime profile, resource readiness, rights or release approval.
- `astudio plan examples/contracts/orbit-v1.json`: same validation, read-only scene counts/durations; no adapter selection or executable plan.
- `astudio render JOB --work-dir DIR --preview` (or --final), `astudio resume DIR`, `astudio verify DIR`: intentionally unavailable, exit 3, no output directory or media created.
- profiles setup and batch are not implemented or advertised.

## Boundaries
The package includes byte-identical frozen R03.01 validator and schema in _protocol; repository originals remain authoritative, drift test compares both. N01.02 must maintain compatibility and centralize semantic validation without silent protocol changes. Defaults keep render/network disabled and approved profiles empty. Input limited to 2 MB and regular files; later worker/asset filesystem isolation is separate. JSON diagnostic output is redacted; errors return numeric exit code and no fabricated evidence path (null, evidence_written=false). It is a CLI diagnostic, not a persisted worker error envelope. N01.02 supplies stable error reasons, safe JSON pointers and static budget/capability checks. Actual runtime preflight and selection remain N01.03. No actual renderer pin, production readiness, Windows qualification or media approval.

Exit codes follow DESIGN_CONTRACTS: 0 success within command scope, 2 invalid, 3 unsupported, 4 dependency, 5 budget, 6 worker, 7 verify, 8 conflict, 9 cancel, 10 internal.
Tests: `python -m unittest discover -s tests/unit -p 'test_*.py' -v` and `python -m unittest discover -s tests -p 'test_protocol*_v1.py' -v` after install. CI additionally checks syntax, whitespace and installed console from outside checkout.

## N01.03 candidate selection
See [engine registry and preflight](ENGINE_REGISTRY.md). Doctor now reports real capacity and dependency blockers. Explicit `plan JOB --development-probe --lock-file profiles/math-2d/uv.lock --scratch-dir EXISTING_DIR` selects only a development candidate after checks; it never starts a worker. Default plan is still a read-only summary. No production profile is approved.

## N01.04 checkpoint store
The tested [local checkpoint API](RUN_STORE.md) implements content hashes, exclusive job locking, atomic manifests, explicit recovery and selective invalidation. CLI resume/verify/render still require worker integration; no claim of completed media execution.

## N02.01 explicit development worker
See [Manim worker](MANIM_WORKER.md). The dedicated synthetic supervisor has rendered a real preview with a verified frame grid. General CLI `render`, `resume`, `verify` remain blocked until integration; generic doctor readiness is not proof of this dedicated probe's capability. No production profile approved.

## N03.01 profile setup
See [automatic profile setup and owned cache](PROFILE_SETUP.md). Explicit `python -m animation_studio.runtime.setup` prepares or reuses a verified math-2d Linux development environment and returns the interpreter path. The renderer never installs packages. Actual cold/warm/offline setup and isolated-network synthetic render are recorded in N03.01 evidence. General CLI integration, Windows and production approval remain pending.
