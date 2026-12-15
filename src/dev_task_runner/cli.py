"""CLI for dev-task-runner."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import TaskRunner, load_tasks


def build_parser():
    p = argparse.ArgumentParser(
        prog="dev-task-runner", description="Run a DAG of shell tasks with caching."
    )
    p.add_argument("--tasks", required=True, type=Path, help="tasks JSON file")
    p.add_argument("--root", default=".", help="working directory")
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true", help="ignore the cache")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        runner = TaskRunner(load_tasks(args.tasks), root=args.root)
        report = runner.run(jobs=args.jobs, dry_run=args.dry_run, force=args.force)
        if args.format == "json":
            print(json.dumps(report, indent=2))
        else:
            for name, result in report["results"].items():
                print(f"{name}: {result['status']}")
        return 0 if report["ok"] else 1
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
