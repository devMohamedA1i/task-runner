# dev-task-runner

DAG-based local task runner with content-hash caching, level-parallel execution, and dry-run support (a tiny Make/Taskfile). Built with Python for developer tooling, ASTs, code generators, and linters, it is designed to run locally and be exercised entirely offline in tests.

## Problem

Build steps declare dependencies and inputs. This runner executes them in topological levels, skips unchanged work via content hashes, and stops downstream tasks on failure.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Run tasks from JSON:

```bash
dev-task-runner --tasks tasks.json --jobs 2
```

3. Dry-run the plan:

```bash
dev-task-runner --tasks tasks.json --dry-run --format json
```

## Architecture

Tasks are `{cmd, deps, inputs, outputs}`. The cache key hashes the command plus input file bytes; a cached hit also requires declared outputs to exist. Ready tasks in a level run in parallel when `--jobs > 1`.

## Usage

```python
from dev_task_runner import TaskRunner, load_tasks

runner = TaskRunner(load_tasks("tasks.json"))
print(runner.run()["ok"])
```

CLI flags: required `--tasks PATH`, `--root`, `--jobs`, `--dry-run`, `--force`, and `--format {text,json}`.

## License

Apache-2.0. See [LICENSE](LICENSE).
