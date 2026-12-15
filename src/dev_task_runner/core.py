"""DAG-based local task runner with content-hash caching."""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def load_tasks(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    tasks = data.get("tasks", data) if isinstance(data, dict) else data
    if isinstance(tasks, dict):
        return tasks
    return {str(t["name"]): t for t in tasks}


def topo_levels(tasks):
    deps = {name: list(spec.get("deps", []) or []) for name, spec in tasks.items()}
    levels = []
    done = set()
    remaining = dict(deps)
    while remaining:
        ready = sorted(n for n, d in remaining.items() if all(dep in done for dep in d))
        if not ready:
            raise ValueError(f"cycle or missing deps among: {sorted(remaining)}")
        levels.append(ready)
        done.update(ready)
        for name in ready:
            del remaining[name]
    return levels


def content_hash(task, root):
    digest = hashlib.sha256()
    digest.update(str(task.get("cmd", "")).encode())
    for rel in task.get("inputs", []) or []:
        target = Path(root) / rel
        digest.update(rel.encode())
        if target.exists():
            digest.update(target.read_bytes())
        else:
            digest.update(b"<missing>")
    return digest.hexdigest()


class TaskRunner:
    def __init__(self, tasks, root=".", cache_file=".taskcache.json", clock=time.time):
        self.tasks = tasks
        self.root = Path(root)
        self.cache_file = (
            Path(cache_file) if Path(cache_file).is_absolute() else self.root / cache_file
        )
        self.clock = clock

    def _load_cache(self):
        if self.cache_file.exists():
            return json.loads(self.cache_file.read_text(encoding="utf-8"))
        return {}

    def _save_cache(self, cache):
        self.cache_file.write_text(json.dumps(cache, indent=2, sort_keys=True), encoding="utf-8")

    def _outputs_exist(self, task):
        return all((self.root / out).exists() for out in task.get("outputs", []) or [])

    def _run_one(self, name, cache, dry_run, force):
        task = self.tasks[name]
        digest = content_hash(task, self.root)
        if not dry_run and not force and cache.get(name) == digest and self._outputs_exist(task):
            return {"task": name, "status": "cached", "returncode": 0}
        if dry_run:
            return {
                "task": name,
                "status": "would-run",
                "returncode": 0,
                "cmd": task.get("cmd", ""),
            }
        started = self.clock()
        proc = subprocess.run(
            task.get("cmd", ""), shell=True, cwd=self.root, capture_output=True, text=True
        )
        elapsed = round(self.clock() - started, 4)
        if proc.returncode == 0:
            cache[name] = digest
            return {
                "task": name,
                "status": "ran",
                "returncode": 0,
                "seconds": elapsed,
                "stdout": proc.stdout.strip(),
            }
        return {
            "task": name,
            "status": "failed",
            "returncode": proc.returncode,
            "seconds": elapsed,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        }

    def run(self, jobs=1, dry_run=False, force=False):
        levels = topo_levels(self.tasks)
        cache = self._load_cache()
        results = []
        failed = False
        for level in levels:
            if failed and not dry_run:
                for name in level:
                    results.append({"task": name, "status": "skipped", "returncode": -1})
                continue
            if jobs and jobs > 1 and len(level) > 1 and not dry_run:
                with ThreadPoolExecutor(max_workers=int(jobs)) as pool:
                    level_results = list(
                        pool.map(lambda n: self._run_one(n, cache, dry_run, force), level)
                    )
            else:
                level_results = [self._run_one(n, cache, dry_run, force) for n in level]
            results.extend(level_results)
            if any(r["status"] == "failed" for r in level_results):
                failed = True
        if not dry_run:
            self._save_cache(cache)
        return {"ok": not failed, "results": {r["task"]: r for r in results}, "levels": levels}
