import json

from dev_task_runner import TaskRunner, topo_levels
from dev_task_runner.cli import main


def make_tasks(root):
    (root / "in.txt").write_text("hello")
    tasks = {
        "greet": {
            "cmd": "python3 -c \"open('out.txt','w').write(open('in.txt').read().upper())\"",
            "inputs": ["in.txt"],
            "outputs": ["out.txt"],
        },
        "twice": {
            "cmd": "python3 -c \"open('out2.txt','w').write(open('out.txt').read()*2)\"",
            "deps": ["greet"],
            "inputs": ["out.txt"],
            "outputs": ["out2.txt"],
        },
    }
    return tasks


def test_levels_and_cache(tmp_path):
    tasks = make_tasks(tmp_path)
    assert topo_levels(tasks) == [["greet"], ["twice"]]
    runner = TaskRunner(tasks, root=tmp_path)
    first = runner.run()
    assert first["ok"] is True
    assert (tmp_path / "out2.txt").read_text() == "HELLOHELLO"
    second = runner.run()
    assert second["results"]["greet"]["status"] == "cached"
    (tmp_path / "in.txt").write_text("bye")
    third = runner.run()
    assert third["results"]["greet"]["status"] == "ran"


def test_cli(tmp_path, capsys):
    tasks = make_tasks(tmp_path)
    path = tmp_path / "tasks.json"
    path.write_text(json.dumps({"tasks": tasks}))
    assert main(["--tasks", str(path), "--root", str(tmp_path), "--format", "json"]) == 0
    assert '"ok": true' in capsys.readouterr().out
