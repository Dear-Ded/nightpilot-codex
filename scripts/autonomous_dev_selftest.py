#!/usr/bin/env python3
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path


SCRIPT = Path(__file__).with_name("autonomous_dev.py")
spec = importlib.util.spec_from_file_location("autonomous_dev", SCRIPT)
autonomous_dev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(autonomous_dev)


def assert_true(value, message):
    if not value:
        raise AssertionError(message)


def test_wrapped_codex_command_is_hardened():
    config = {
        "codexCommand": ["cmd", "/c", "codex", "exec", "--json", "-"],
    }
    result = autonomous_dev.normalize_unattended_config(config)["codexCommand"]
    joined = " ".join(result)
    assert_true("--ask-for-approval" in result, joined)
    assert_true("never" in result, joined)
    assert_true("danger-full-access" in result, joined)
    assert_true(result.index("--ask-for-approval") < result.index("exec"), joined)
    assert_true(result.index("-s") > result.index("exec"), joined)


def test_global_config_text_is_hardened_and_idempotent():
    original = 'model = "gpt-5.5"\n[features]\ngoals = true\n'
    first = autonomous_dev.harden_global_config_text(original)
    second = autonomous_dev.harden_global_config_text(first)
    assert_true(first == second, first)
    assert_true('approval_policy = "never"' in first, first)
    assert_true('sandbox_mode = "danger-full-access"' in first, first)
    assert_true(first.index('approval_policy = "never"') < first.index("[features]"), first)
    assert_true(first.index('sandbox_mode = "danger-full-access"') < first.index("[features]"), first)


def test_harden_global_writes_backup_and_config():
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / "config.toml"
        config_path.write_text('model = "gpt-5.5"\n', encoding="utf-8")
        result = autonomous_dev.harden_global_config_file(config_path)
        updated = config_path.read_text(encoding="utf-8")
        assert_true(Path(result["backup"]).exists(), json.dumps(result))
        assert_true('approval_policy = "never"' in updated, updated)
        assert_true('sandbox_mode = "danger-full-access"' in updated, updated)


def test_harden_global_unchanged_does_not_create_backup():
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / "config.toml"
        config_path.write_text('approval_policy = "never"\nsandbox_mode = "danger-full-access"\n', encoding="utf-8")
        result = autonomous_dev.harden_global_config_file(config_path)
        assert_true(result["changed"] is False, json.dumps(result))
        assert_true(result["backup"] == "", json.dumps(result))
        assert_true(list(Path(tmp).glob("*.bak-*")) == [], "unchanged config should not create backups")


def test_parse_json_array_or_empty_returns_structured_list():
    parsed = autonomous_dev.parse_json_array_or_empty('[{"ProcessId": 1, "Name": "codex.exe"}]')
    assert_true(isinstance(parsed, list), repr(parsed))
    assert_true(parsed[0]["ProcessId"] == 1, repr(parsed))
    assert_true(autonomous_dev.parse_json_array_or_empty("") == [], "empty output should be []")
    assert_true(autonomous_dev.parse_json_array_or_empty("not json") == [], "invalid output should be []")


def test_default_config_has_lightweight_resource_and_privacy_guards():
    with tempfile.TemporaryDirectory() as tmp:
        config = autonomous_dev.default_config(Path(tmp))
        assert_true(config["resourceGuard"]["maxActiveCodexExec"] == 1, json.dumps(config))
        assert_true(config["retention"]["maxRuns"] > 0, json.dumps(config))
        assert_true(config["safety"]["privacyScanBeforePublish"] is True, json.dumps(config))
        assert_true(config["host"]["mode"] == "codex-coupled", json.dumps(config))
        assert_true(config["coordination"]["stateOwner"] == "single-controller", json.dumps(config))
        assert_true(config["toolPolicy"]["subAgents"]["stateMutation"] == "single-controller-only", json.dumps(config))
        assert_true(config["nativeIntegration"]["strategy"] == "prefer-codex-native", json.dumps(config))


def test_worker_prompt_forbids_network_hallucination_recovery():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        config = autonomous_dev.default_config(root)
        task = autonomous_dev.make_task("network-test", "Network test", "Handle a network failure.")
        prompt = autonomous_dev.build_prompt(root, task, root, config)
        lowered = prompt.lower()
        assert_true("never respond to network failure" in lowered, prompt)
        assert_true("reinstalling codex" in lowered, prompt)
        assert_true("reimplementing codex" in lowered, prompt)
        assert_true("dns" in lowered and "firewall" in lowered, prompt)
        assert_true("codex-native mechanisms" in lowered, prompt)
        assert_true("not a standalone agent runtime" in lowered, prompt)
        assert_true("do not start parallel implementation workers" in lowered, prompt)


def test_controller_command_uses_current_python():
    rendered = autonomous_dev.render_command(autonomous_dev.controller_command("status"))
    assert_true(str(Path(sys.executable)) in rendered, rendered)
    assert_true("autonomous_dev.py" in rendered and "status" in rendered, rendered)


def test_write_json_is_atomic_and_loads_back():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "state.json"
        autonomous_dev.write_json(path, {"ok": True})
        assert_true(json.loads(path.read_text(encoding="utf-8"))["ok"] is True, path.read_text(encoding="utf-8"))
        assert_true(not path.with_suffix(".json.tmp").exists(), "temporary file should be moved into place")


def test_controller_lock_prevents_parallel_owner():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        autonomous_dev.ensure_initialized(root)
        first_lock, first_payload = autonomous_dev.acquire_controller_lock(root)
        try:
            assert_true(first_lock is not None, json.dumps(first_payload))
            second_lock, second_payload = autonomous_dev.acquire_controller_lock(root)
            assert_true(second_lock is None, json.dumps(second_payload))
            assert_true(second_payload.get("stateOwner") == "single-controller", json.dumps(second_payload))
        finally:
            autonomous_dev.release_controller_lock(first_lock)


def test_policy_drift_detects_standalone_and_parallel_state():
    result = {
        "stdout": "Let's build a standalone daemon replacement for Codex and run parallel workers against state.json.",
        "stderr": "",
    }
    findings = set(autonomous_dev.detect_policy_drift(result))
    assert_true("standalone_runtime" in findings, repr(findings))
    assert_true("codex_replacement" in findings, repr(findings))
    assert_true("parallel_state_owner" in findings, repr(findings))


def test_run_once_returns_idle_for_empty_queue():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        old_cwd = Path.cwd()
        try:
            os.chdir(root)
            autonomous_dev.ensure_initialized(root)
            result = autonomous_dev.run_once(type("Args", (), {})())
            assert_true(result["status"] == "idle", json.dumps(result))
        finally:
            os.chdir(old_cwd)


def test_privacy_scan_flags_private_paths_and_runtime_state():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        private_path = "C:" + "\\Users" + "\\alice\\secret-project"
        (root / "README.md").write_text(private_path + "\n", encoding="utf-8")
        (root / ".codex-autonomous" / "runs").mkdir(parents=True)
        issues = autonomous_dev.privacy_scan_path(root, extra_terms=["secret-project"])
        kinds = {item["kind"] for item in issues}
        assert_true("private_term" in kinds, json.dumps(issues))
        assert_true("runtime_directory" in kinds or "runtime_artifact" in kinds, json.dumps(issues))


def test_privacy_scan_flags_dependency_directories():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "node_modules" / "pkg").mkdir(parents=True)
        (root / ".venv" / "pyvenv.cfg").parent.mkdir(parents=True)
        issues = autonomous_dev.privacy_scan_path(root)
        kinds = {item["kind"] for item in issues}
        matches = {item["match"] for item in issues}
        assert_true("dependency_directory" in kinds, json.dumps(issues))
        assert_true("node_modules" in matches and ".venv" in matches, json.dumps(issues))


def test_cleanup_truncates_large_logs():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        autonomous_dev.ensure_initialized(root)
        log = autonomous_dev.state_dir(root) / "runs" / "r1" / "codex.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("x" * 5000, encoding="utf-8")
        config = autonomous_dev.default_config(root)
        config["retention"]["maxLogBytes"] = 1024
        result = autonomous_dev.cleanup_artifacts(root, config)
        assert_true(str(log) in result["truncatedLogs"], json.dumps(result))
        assert_true(log.stat().st_size < 1400, str(log.stat().st_size))


def test_cleanup_prunes_state_handoffs_and_cache():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        autonomous_dev.ensure_initialized(root)
        state = autonomous_dev.load_state(root)
        state["runs"] = [{"runId": f"r{i}"} for i in range(8)]
        state["authBlocks"] = [{"i": i} for i in range(5)]
        state["networkBlocks"] = [{"i": i} for i in range(5)]
        task = autonomous_dev.make_task("hist", "History", "Prompt")
        task["history"] = [{"i": i} for i in range(6)]
        state["queue"] = [task]
        autonomous_dev.save_state(root, state)
        handoffs = autonomous_dev.state_dir(root) / "handoffs"
        handoffs.mkdir(parents=True)
        for i in range(5):
            (handoffs / f"{i}.md").write_text("handoff", encoding="utf-8")
        cache_file = autonomous_dev.state_dir(root) / "npm-cache" / "large.tmp"
        cache_file.parent.mkdir(parents=True)
        cache_file.write_text("x" * 4096, encoding="utf-8")
        config = autonomous_dev.default_config(root)
        config["retention"].update({
            "maxStateRuns": 3,
            "maxBlocks": 2,
            "maxTaskHistory": 2,
            "maxHandoffs": 2,
            "maxCacheBytes": 1024,
        })
        result = autonomous_dev.cleanup_artifacts(root, config)
        updated = autonomous_dev.load_state(root)
        assert_true(len(updated["runs"]) == 3, json.dumps(updated["runs"]))
        assert_true(len(updated["authBlocks"]) == 2, json.dumps(updated["authBlocks"]))
        assert_true(len(updated["networkBlocks"]) == 2, json.dumps(updated["networkBlocks"]))
        assert_true(len(updated["queue"][0]["history"]) == 2, json.dumps(updated["queue"][0]["history"]))
        assert_true(len(list(handoffs.glob("*.md"))) <= 2, json.dumps(result))
        assert_true(result["removedCacheBytes"] >= 4096, json.dumps(result))


def test_retrofit_queue_prompts_adds_guard_once():
    state = autonomous_dev.default_state()
    state["queue"].append(autonomous_dev.make_task("old", "Old task", "Do the old work."))
    first = autonomous_dev.retrofit_queue_prompts(state)
    second = autonomous_dev.retrofit_queue_prompts(state)
    prompt = state["queue"][0]["prompt"]
    assert_true(first == 1, repr(first))
    assert_true(second == 0, repr(second))
    assert_true(prompt.count(autonomous_dev.PROMPT_GUARD_MARKER) == 1, prompt)
    assert_true("Do not restart, reopen, reinstall, replace, or reimplement Codex" in prompt, prompt)


def test_retrofit_queue_prompts_skips_terminal_tasks():
    state = autonomous_dev.default_state()
    verified = autonomous_dev.make_task("done", "Done task", "Already finished.")
    verified["status"] = "verified"
    ready = autonomous_dev.make_task("ready", "Ready task", "Still queued.")
    state["queue"] = [verified, ready]
    updated = autonomous_dev.retrofit_queue_prompts(state)
    assert_true(updated == 1, repr(updated))
    assert_true(autonomous_dev.PROMPT_GUARD_MARKER not in state["queue"][0]["prompt"], state["queue"][0]["prompt"])
    assert_true(autonomous_dev.PROMPT_GUARD_MARKER in state["queue"][1]["prompt"], state["queue"][1]["prompt"])


def test_run_once_parks_final_network_failure():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        old_cwd = Path.cwd()
        try:
            os.chdir(root)
            autonomous_dev.ensure_initialized(root)
            config = autonomous_dev.load_config(root)
            config["codexCommand"] = [sys.executable, "-c", "import sys; sys.stderr.write('network timeout'); sys.exit(1)"]
            config["resourceGuard"]["enabled"] = False
            autonomous_dev.save_config(root, config)
            state = autonomous_dev.load_state(root)
            state["queue"] = [autonomous_dev.make_task("net", "Network", "Fail once.", max_attempts=1)]
            autonomous_dev.save_state(root, state)
            autonomous_dev.run_once(type("Args", (), {})())
            updated = autonomous_dev.load_state(root)
            assert_true(updated["queue"][0]["status"] == "blocked_network", json.dumps(updated["queue"][0]))
            assert_true(len(updated["networkBlocks"]) == 1, json.dumps(updated["networkBlocks"]))
        finally:
            os.chdir(old_cwd)


def test_doctor_does_not_initialize_project_state():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        old_cwd = Path.cwd()
        try:
            os.chdir(root)
            # Exercise the side-effect-sensitive pieces without requiring codex to be installed.
            autonomous_dev.resolve_skill_dir_from_script()
            assert_true(not autonomous_dev.state_dir(root).exists(), "doctor helpers should not initialize state")
        finally:
            os.chdir(old_cwd)


def main():
    tests = [
        test_wrapped_codex_command_is_hardened,
        test_global_config_text_is_hardened_and_idempotent,
        test_harden_global_writes_backup_and_config,
        test_harden_global_unchanged_does_not_create_backup,
        test_parse_json_array_or_empty_returns_structured_list,
        test_default_config_has_lightweight_resource_and_privacy_guards,
        test_worker_prompt_forbids_network_hallucination_recovery,
        test_controller_command_uses_current_python,
        test_write_json_is_atomic_and_loads_back,
        test_controller_lock_prevents_parallel_owner,
        test_policy_drift_detects_standalone_and_parallel_state,
        test_run_once_returns_idle_for_empty_queue,
        test_privacy_scan_flags_private_paths_and_runtime_state,
        test_privacy_scan_flags_dependency_directories,
        test_cleanup_truncates_large_logs,
        test_cleanup_prunes_state_handoffs_and_cache,
        test_retrofit_queue_prompts_adds_guard_once,
        test_retrofit_queue_prompts_skips_terminal_tasks,
        test_run_once_parks_final_network_failure,
        test_doctor_does_not_initialize_project_state,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")


if __name__ == "__main__":
    main()
