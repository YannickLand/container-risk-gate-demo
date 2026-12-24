# Container risk gate (demonstration)

A pull request workflow that analyses changed Docker Compose files with the container image of the container risk factsheet tool and fails the job when a change introduces an attack action at or above a configured risk level.

- `compose.yml`: the demonstration deployment (one service, an internal network).
- `.github/workflows/risk-gate.yml`: runs on pull requests that change a Compose file; builds the tool image from a pinned tool commit (cached between runs), then calls the gate script.
- `gate/run_gate.sh`: analyses the changed Compose files at the base and head revisions.
- `gate/risk_gate.py`: the wrapper. The tool itself exits with status 0 for every valid input, whatever the risk; only the wrapper applies a threshold.

Gate policy: an absent, empty, or unparsable factsheet is an error (exit status 2, the job fails); a risk level equal to or above the threshold (`FAIL_AT`, default `Significant`) is a finding; a finding that is already present in the base revision does not fail the job; a new finding does (exit status 1).

The pull requests of this repository are change scenarios: S1 changes only an image tag, S2 introduces `pid: host`, S3 removes it again (against a base that has it), and S4 introduces invalid YAML.
