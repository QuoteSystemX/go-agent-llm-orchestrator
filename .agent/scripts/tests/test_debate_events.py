#!/usr/bin/env python3
"""Debates report their progress on the bus, and never fail because of it."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from context import debate_events
from orchestration import (
    agent_arena,
    agent_breeder,
    arbitrator,
    arena_engine,
    blameless_retro,
    dag_runner,
    hidden_war_room,
    squad_orchestrator,
    war_room_manager,
)
from orchestration.squad_schemas import AgentNode, HierarchyGraph, TaskState


@pytest.fixture
def debates(tmp_path, monkeypatch):
    path = tmp_path / "debates"
    monkeypatch.setattr(debate_events, "DEBATES_DIR", path)
    return path


def read_run(debates):
    (path,) = debates.glob("*.jsonl")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def turns(events):
    return [(e["agent"], e["round"]) for e in events if e["event"] == "turn_end"]


def test_hidden_war_room_records_every_role(debates, monkeypatch):
    reply = '{"status": "approved", "confidence": 0.8, "conditions": [], "summary": "déjà vu"}'
    monkeypatch.setattr(hidden_war_room, "query_llm_safe", lambda **_: (reply, "ollama", {"model": "qwen"}))
    monkeypatch.setattr(hidden_war_room, "bus_manager", None)

    hidden_war_room.run_war_room("topic")

    events = read_run(debates)
    assert events[0]["event"] == "debate_start"
    assert events[0]["agents"] == ["optimist", "skeptic", "user-advocate", "arbitrator"]
    assert turns(events) == [(role, 1) for role in events[0]["agents"]]
    assert events[2]["model"] == "qwen" and events[2]["text"] == reply
    assert events[-1]["event"] == "debate_end"
    assert (events[-1]["status"], events[-1]["outcome"], events[-1]["summary"]) == ("completed", "approved", "déjà vu")
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))


def test_agent_arena_records_rounds_and_winner(debates, monkeypatch):
    monkeypatch.setattr("lib.llm_client.query_llm_safe", lambda *_, **__: ("b", "cloud", {"model": "m"}))

    report = agent_arena.conduct_debate("sid", "role", ["a", "b"], "task")

    events = read_run(debates)
    assert turns(events) == [("a", 1), ("b", 1), ("a", 2), ("b", 2), (agent_arena.JUDGE_AGENT, 3)]
    assert events[-1]["outcome"] == report["winner"] == "b"


def test_arena_marks_a_judge_that_named_nobody(debates, monkeypatch):
    monkeypatch.setattr("lib.llm_client.query_llm_safe", lambda *_, **__: ("no idea", "cloud", {}))

    agent_arena.conduct_debate("sid", "role", ["a", "b"], "task")

    assert read_run(debates)[-2]["source"] == "fallback"


def test_true_arena_records_models(debates, tmp_path, monkeypatch):
    monkeypatch.setattr(arena_engine, "ARENA_REPORTS_DIR", tmp_path / "reports")
    monkeypatch.setattr(arena_engine, "_pick_judge", lambda models: "m2")
    monkeypatch.setattr(arena_engine, "query_llm", lambda prompt, model: (f"from {model}", {}))

    arena_engine.run_duel("question", ["m1", "m2"])

    events = read_run(debates)
    assert turns(events) == [("m1", 1), ("m2", 1), ("judge: m2", 2)]
    assert events[-1]["summary"] == "from m2"


def test_true_arena_names_the_model_that_answered(debates, tmp_path, monkeypatch):
    prompts = []

    def claude_in_place_of_m1(prompt, model):
        prompts.append(prompt)
        return "text", {"model": "sonnet", "provider": "claude-code"} if model == "m1" else {"model": model, "provider": "jan"}

    monkeypatch.setattr(arena_engine, "ARENA_REPORTS_DIR", tmp_path / "reports")
    monkeypatch.setattr(arena_engine, "_pick_judge", lambda models: "m2")
    monkeypatch.setattr(arena_engine, "query_llm", claude_in_place_of_m1)

    arena_engine.run_duel("question", ["m1", "m2"])

    (path,) = debates.glob("*.jsonl")
    ends = [e for e in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if e["event"] == "turn_end"]
    assert [(e["source"], e["model"]) for e in ends] == [("claude-code", "sonnet"), ("jan", "m2"), ("jan", "m2")]
    assert "sonnet via claude-code, in place of m1" in prompts[-1]
    (report,) = (tmp_path / "reports").glob("*.md")
    assert "sonnet via claude-code, in place of m1" in report.read_text()


def test_council_of_sages_records_three_rounds(debates, monkeypatch):
    reply = '{"status": "approved", "confidence": 0.8, "summary": "fine"}'
    monkeypatch.setattr(arbitrator, "query_llm_safe", lambda **_: (reply, "ollama", {"model": "qwen"}))
    monkeypatch.setattr(arbitrator, "_push_verdict", lambda *_: None)
    monkeypatch.setattr(arbitrator, "_get_staged_files", list)

    verdict = arbitrator.run_consensus("plan-1", "\n# Split the service\n\nDetails")

    events = read_run(debates)
    assert events[0]["topic"] == "plan-1: Split the service"
    assert turns(events) == [("challenger (red team)", 1), ("proposer", 2), ("arbitrator", 3)]
    assert events[2]["model"] == "qwen"
    assert (events[-1]["outcome"], events[-1]["confidence"]) == ("approved", verdict["confidence"])


def test_council_of_sages_without_a_model_is_marked(debates, monkeypatch):
    monkeypatch.setattr(arbitrator, "query_llm_safe", lambda **_: ("[LLM Unavailable]", "stub", {}))
    monkeypatch.setattr(arbitrator, "_check_syntax_offline", lambda: (True, []))
    monkeypatch.setattr(arbitrator, "_push_verdict", lambda *_: None)
    monkeypatch.setattr(arbitrator, "_get_staged_files", list)

    arbitrator.run_consensus("plan-1", "text")

    events = read_run(debates)
    assert turns(events) == [("challenger (red team)", 1)] and events[-2]["source"] == "stub"
    assert "[OFFLINE]" in events[-1]["summary"]


@pytest.mark.parametrize("answer, sources", [
    ({"id": "x", "content": {"summary": "nil pointer"}}, ["bus", "bus", "program"]),
    (None, ["no-answer", "no-answer", "program"]),
    ({"author": "war_room_manager", "content": {}}, ["no-answer", "no-answer", "program"]),
])
def test_war_room_manager_tells_an_answer_from_silence(debates, monkeypatch, answer, sources):
    class Bus:
        push = staticmethod(lambda *_: None)
        wait_for_object = staticmethod(lambda *_, **__: {"content": {"stderr": "panic"}})

    monkeypatch.setattr(war_room_manager, "bus_manager", Bus)
    monkeypatch.setattr(war_room_manager, "_poll_bus", lambda *_, **__: answer)
    monkeypatch.setattr(war_room_manager, "_activate_git_ops", lambda *_: {"branch": "fix/x", "status": "no_changes"})

    war_room_manager.manage_war_room("inc-1")

    events = read_run(debates)
    assert turns(events) == [("debugger", 1), ("test-engineer", 2), ("git-ops", 3)]
    assert [e["source"] for e in events if e["event"] == "turn_end"] == sources
    assert events[-1]["outcome"] == "no_changes"
    assert ("no agent proposed a fix" in events[-1]["summary"]) == ("no-answer" in sources)


def squad(dry_run):
    names = {"cto": ["backend-lead"], "backend-lead": ["go-specialist", "test-engineer"], "go-specialist": [], "test-engineer": []}
    nodes = {n: AgentNode(name=n, domains=[], delegates_to=d) for n, d in names.items()}
    return squad_orchestrator.ExecutionEngine(HierarchyGraph(nodes=nodes), dry_run=dry_run)


def test_squad_records_agents_and_failed_tests(debates, tmp_path, monkeypatch):
    results = iter([(False, "compile error"), (True, None)])
    monkeypatch.setattr(squad_orchestrator, "BUS_OUTPUTS_DIR", tmp_path)
    monkeypatch.setattr(squad_orchestrator, "query_llm_safe", lambda **_: ("backend-lead", "jan", {"model": "m"}))
    monkeypatch.setattr("orchestration.dead_ends.clear_dead_ends", lambda: None)
    monkeypatch.setattr("time.sleep", lambda _: None)
    engine = squad(dry_run=False)
    monkeypatch.setattr(engine, "_run_tests", lambda: next(results))

    engine.run(TaskState(issue_description="injected context, then the task"), "the task")

    events = read_run(debates)
    assert events[0]["topic"] == "the task"
    # The developer and the tester of round 3 work in parallel, so their order is not fixed.
    assert sorted(turns(events), key=lambda t: (t[1], t[0])) == [
        ("cto", 1), ("backend-lead", 2), ("go-specialist", 3), ("test-engineer", 3),
        ("go test", 4), ("go-specialist", 4), ("go test", 5),
    ]
    checks = [e for e in events if e["event"] == "turn_end" and e["agent"] == "go test"]
    assert [(e["source"], e["text"]) for e in checks] == [("program", "compile error"), ("program", "passed")]
    assert (events[-1]["outcome"], events[-1]["summary"]) == ("completed", "go test: completed after 2 attempt(s)")


def test_a_dry_run_of_the_squad_is_not_shown_as_real(debates, tmp_path, monkeypatch):
    monkeypatch.setattr(squad_orchestrator, "BUS_OUTPUTS_DIR", tmp_path)

    state = squad(dry_run=True).run(TaskState(issue_description="t"))

    events = read_run(debates)
    assert {e["source"] for e in events if e["event"] == "turn_end"} == {"dry-run"}
    assert events[-1]["outcome"] == "dry run"
    assert state.test_results["status"] == "not run (dry run)"


def test_dag_records_tasks_by_depth(debates, tmp_path, monkeypatch, capsys):
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    (tasks / "1.md").write_text("---\nid: build\nagent: debugger\ndependencies:\n  - design\nstatus: pending\n---\nb")
    (tasks / "2.md").write_text("---\nid: design\nagent: debugger\nstatus: pending\n---\na")
    agents = tmp_path / ".agent" / "agents"
    agents.mkdir(parents=True)
    (agents / "debugger.md").write_text("---\nname: debugger\n---\nrules")
    monkeypatch.setattr(dag_runner, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(dag_runner, "TASKS_DIR", tasks)
    monkeypatch.setattr(dag_runner, "query_llm_safe", lambda **_: ("done", "jan", {"model": "m"}))

    with pytest.raises(SystemExit) as stop:
        dag_runner.main()

    events = read_run(debates)
    assert stop.value.code == 0
    assert events[0]["agents"] == ["debugger (design)", "debugger (build)"]
    assert turns(events) == [("debugger (design)", 1), ("debugger (build)", 2)]
    assert (events[-1]["status"], events[-1]["summary"]) == ("completed", "2 of 2 tasks completed")


def test_depth_of_a_dense_graph_is_quick():
    class Node:
        def __init__(self, i):
            self.dependencies = [f"n{i - 1}", f"n{i - 2}", "unknown"]

    assert dag_runner.depths({f"n{i}": Node(i) for i in range(200)})["n199"] == 200


def test_blameless_retro_records_both_agents(debates, tmp_path, monkeypatch):
    incidents = [{"incident_id": i, "root_cause_signature": "nil"} for i in "ab"]
    monkeypatch.setattr(blameless_retro, "_load_incidents", lambda since: incidents)
    monkeypatch.setattr(blameless_retro, "RETRO_STATE", tmp_path / "state.json")
    monkeypatch.setattr(blameless_retro, "DECISIONS_DIR", tmp_path)
    monkeypatch.setattr(blameless_retro, "call_mcp_broker", lambda *_: {"response": "r", "provider": "jan", "model_used": "m"})

    (adr,) = blameless_retro.run(7, dry_run=False)

    events = read_run(debates)
    assert turns(events) == [("debugger", 1), ("sre-engineer", 2)]
    assert (events[2]["source"], events[2]["model"]) == ("jan", "m")
    assert (events[-1]["outcome"], events[-1]["summary"]) == ("ADR proposed", adr.name)


def test_dag_names_the_failed_task(debates, tmp_path, monkeypatch):
    (tmp_path / "t.md").write_text("---\nid: lost\nagent: nobody\nstatus: pending\n---\nb")
    monkeypatch.setattr(dag_runner, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(dag_runner, "TASKS_DIR", tmp_path)

    with pytest.raises(SystemExit) as stop:
        dag_runner.main()

    end = read_run(debates)[-1]
    assert stop.value.code == 1
    assert (end["outcome"], end["summary"]) == ("failed", "0 of 1 tasks completed; failed: lost")


@pytest.mark.parametrize("need, speakers, outcome", [
    (True, ["agent-breeder", "prompt-specialist"], "proposed: x-agent"),
    (False, ["agent-breeder"], "no new agent needed"),
])
def test_agent_breeder_records_both_roles(debates, tmp_path, monkeypatch, need, speakers, outcome):
    reply = json.dumps({"need_new_agent": need, "reasoning": "r", "agent_name": "x-agent", "description": "d",
                        "domains": ["x"], "skills": ["y"], "initial_instructions": "i"})
    monkeypatch.setattr(agent_breeder, "AGENTS_DIR", tmp_path)
    monkeypatch.setattr(agent_breeder, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(agent_breeder, "query_llm", lambda *_, **__: (reply, {"model": "m", "provider": "jan"}))

    agent_breeder.run_breeding()

    events = read_run(debates)
    assert [agent for agent, _ in turns(events)] == speakers
    assert (events[-1]["outcome"], events[2]["source"]) == (outcome, "jan")


def test_parallel_turns_keep_the_sequence(debates):
    def speak(name):
        with debate.turn(name):
            pass

    with debate_events.DebateRun("k", "t", []) as debate:
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(speak, map(str, range(50))))

    assert [e["seq"] for e in read_run(debates)] == list(range(1, 103))


def test_a_crash_is_recorded_and_still_raised(debates):
    with pytest.raises(KeyboardInterrupt):
        with debate_events.DebateRun("k", "t", ["a"]) as debate:
            with debate.turn("a"):
                raise KeyboardInterrupt

    end = read_run(debates)[-1]
    assert (end["event"], end["status"], end["error"]) == ("debate_end", "failed", "KeyboardInterrupt")


def test_half_a_character_from_a_model_does_not_lose_the_turn(debates):
    with debate_events.DebateRun("k", "t", ["a"]) as debate:
        with debate.turn("a") as turn:
            turn.answer("cut \ud83d")

    assert read_run(debates)[2]["text"] == "cut ?"


def test_an_unwritable_bus_does_not_break_the_debate(tmp_path, monkeypatch):
    blocker = tmp_path / "file"
    blocker.write_text("")
    monkeypatch.setattr(debate_events, "DEBATES_DIR", blocker / "debates")

    with debate_events.DebateRun("k", "t", ["a"]) as debate:
        with debate.turn("a") as turn:
            turn.answer("text")
        debate.finish("done")


def test_long_answers_are_cut_and_old_runs_removed(debates, monkeypatch):
    monkeypatch.setattr(debate_events, "KEEP_RUNS", 2)
    debates.mkdir()
    for day in (1, 2, 3):
        (debates / f"2020010{day}T000000-k-x.jsonl").write_text("")

    with debate_events.DebateRun("k", "t", ["a"]) as debate:
        with debate.turn("a") as turn:
            turn.answer("x" * (debate_events.MAX_TEXT_CHARS + 1))

    names = sorted(p.name for p in debates.iterdir())
    assert len(names) == 2 and names[0].startswith("20200103")
    end = json.loads((debates / names[1]).read_text().splitlines()[2])
    assert end["truncated"] and len(end["text"]) == debate_events.MAX_TEXT_CHARS
