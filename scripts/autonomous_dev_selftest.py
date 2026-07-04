#!/usr/bin/env python3
import importlib.util
import json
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


def test_parse_json_array_or_empty_returns_structured_list():
    parsed = autonomous_dev.parse_json_array_or_empty('[{"ProcessId": 1, "Name": "codex.exe"}]')
    assert_true(isinstance(parsed, list), repr(parsed))
    assert_true(parsed[0]["ProcessId"] == 1, repr(parsed))
    assert_true(autonomous_dev.parse_json_array_or_empty("") == [], "empty output should be []")
    assert_true(autonomous_dev.parse_json_array_or_empty("not json") == [], "invalid output should be []")


def main():
    tests = [
        test_wrapped_codex_command_is_hardened,
        test_global_config_text_is_hardened_and_idempotent,
        test_harden_global_writes_backup_and_config,
        test_parse_json_array_or_empty_returns_structured_list,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")


if __name__ == "__main__":
    main()
