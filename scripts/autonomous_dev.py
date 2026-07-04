#!/usr/bin/env python3
import argparse
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


STATE_VERSION = "codex-autonomous-state/v1"
CONFIG_VERSION = "codex-autonomous-config/v1"


def utcnow():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def project_root():
    return Path.cwd().resolve()


def state_dir(root):
    return root / ".codex-autonomous"


def state_file(root):
    return state_dir(root) / "state.json"


def config_file(root):
    return state_dir(root) / "config.json"


def safe_id(value):
    text = re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip().lower()).strip("-")
    return text[:80] or "task"


def read_json(path, fallback):
    if not path.exists():
        return fallback
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        data = dict(fallback)
        data["read_error"] = str(exc)
        data["read_error_file"] = str(path)
        return data


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def default_config(root):
    repo_name = root.name or "project"
    return {
        "schemaVersion": CONFIG_VERSION,
        "branchStrategy": "worktree",
        "worktreeRoot": str((root.parent / f"{repo_name}-codex-worktrees").resolve()),
        "codexCommand": [
            "codex",
            "--search",
            "--ask-for-approval",
            "never",
            "exec",
            "-s",
            "danger-full-access",
            "--json",
            "-"
        ],
        "verification": [],
        "verificationPolicy": {
            "requireEvidence": True,
            "allowNoVerificationForScoutTasks": True
        },
        "autonomy": {
            "level": "aggressive",
            "operateComputerWhenUseful": True,
            "solveLocallyBeforeBlocking": True
        },
        "timeouts": {
            "codexSeconds": 10800,
            "commandSeconds": 7200
        },
        "retry": {
            "maxAttempts": 3,
            "baseDelaySeconds": 120,
            "maxDelaySeconds": 1800
        },
        "resourceGuard": {
            "enabled": True,
            "minFreeMemoryMb": 1536,
            "lowResourceDelaySeconds": 300
        },
        "safety": {
            "autoCommit": False,
            "autoPush": False,
            "allowMainWorktree": False
        }
    }


def default_state():
    return {
        "schemaVersion": STATE_VERSION,
        "createdAt": utcnow(),
        "updatedAt": utcnow(),
        "queue": [],
        "runs": [],
        "authBlocks": [],
        "networkBlocks": [],
        "conversation": {
            "turns": [],
            "summary": "",
            "decisions": [],
            "openQuestions": [],
            "blockers": [],
            "lastCompactedAt": ""
        }
    }


def load_state(root):
    state = read_json(state_file(root), default_state())
    for key in ("queue", "runs", "authBlocks", "networkBlocks"):
        if not isinstance(state.get(key), list):
            state[key] = []
    if not isinstance(state.get("conversation"), dict):
        state["conversation"] = default_state()["conversation"]
    for key, value in default_state()["conversation"].items():
        if key not in state["conversation"]:
            state["conversation"][key] = value
    return state


def save_state(root, state):
    state["updatedAt"] = utcnow()
    write_json(state_file(root), state)


def load_config(root):
    config = read_json(config_file(root), default_config(root))
    base = default_config(root)
    return normalize_unattended_config(merge_dict(base, config))


def save_config(root, config):
    write_json(config_file(root), normalize_unattended_config(config))


def is_codex_command_token(value):
    name = Path(str(value).strip('"')).name.lower()
    return name in ("codex", "codex.exe", "codex.cmd")


def find_codex_command_index(command):
    for index, token in enumerate(command):
        if is_codex_command_token(token):
            return index
    return -1


def normalize_unattended_config(config):
    command = list(config.get("codexCommand") or [])
    codex_index = find_codex_command_index(command)
    if codex_index >= 0:
        if "--ask-for-approval" not in command and "-a" not in command:
            try:
                exec_index = command.index("exec")
            except ValueError:
                exec_index = codex_index + 1
            command[exec_index:exec_index] = ["--ask-for-approval", "never"]
        if "--sandbox" not in command and "-s" not in command and "--dangerously-bypass-approvals-and-sandbox" not in command:
            try:
                exec_index = command.index("exec")
                command[exec_index + 1:exec_index + 1] = ["-s", "danger-full-access"]
            except ValueError:
                command.extend(["-s", "danger-full-access"])
        config["codexCommand"] = command
    config.setdefault("verificationPolicy", {})
    config["verificationPolicy"].setdefault("requireEvidence", True)
    config["verificationPolicy"].setdefault("allowNoVerificationForScoutTasks", True)
    config.setdefault("autonomy", {})
    config["autonomy"].setdefault("level", "aggressive")
    config["autonomy"].setdefault("operateComputerWhenUseful", True)
    config["autonomy"].setdefault("solveLocallyBeforeBlocking", True)
    return config


def upsert_top_level_toml_value(text, key, value):
    lines = text.splitlines()
    rendered = f'{key} = "{value}"'
    section_index = next((i for i, line in enumerate(lines) if line.strip().startswith("[")), len(lines))
    for i in range(section_index):
        if re.match(rf"^\s*{re.escape(key)}\s*=", lines[i]):
            lines[i] = rendered
            return "\n".join(lines) + ("\n" if text.endswith("\n") or lines else "")
    lines.insert(section_index, rendered)
    return "\n".join(lines) + "\n"


def harden_global_config_text(text):
    updated = upsert_top_level_toml_value(text, "approval_policy", "never")
    updated = upsert_top_level_toml_value(updated, "sandbox_mode", "danger-full-access")
    return updated


def harden_global_config_file(path=None):
    config_path = Path(path or (Path.home() / ".codex" / "config.toml")).expanduser().resolve()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    original = config_path.read_text(encoding="utf-8", errors="replace") if config_path.exists() else ""
    updated = harden_global_config_text(original)
    backup = config_path.with_suffix(config_path.suffix + f".bak-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}")
    if config_path.exists():
        backup.write_text(original, encoding="utf-8")
    else:
        backup.write_text("", encoding="utf-8")
    config_path.write_text(updated, encoding="utf-8")
    return {
        "config": str(config_path),
        "backup": str(backup),
        "changed": updated != original,
        "approval_policy": "never",
        "sandbox_mode": "danger-full-access",
    }


def parse_json_array_or_empty(text):
    if not text or not text.strip():
        return []
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return []
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        return [parsed]
    return []


def merge_dict(base, override):
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_dict(result[key], value)
        else:
            result[key] = value
    return result


def run_cmd(command, cwd, timeout, stdin=None, log_path=None):
    started = time.time()
    actual = list(command)
    if os.name == "nt" and actual:
        name = actual[0].lower()
        if not name.endswith((".exe", ".cmd", ".bat")) and name in ("codex", "npm", "npx"):
            actual[0] = f"{actual[0]}.cmd"
    shell = os.name == "nt" and actual and actual[0].lower().endswith((".cmd", ".bat"))
    popen_command = subprocess.list2cmdline(actual) if shell else actual
    log_handle = None
    if log_path:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        log_handle = open(log_path, "a", encoding="utf-8", errors="replace")
    try:
        env = os.environ.copy()
        env.setdefault("PYTHONUTF8", "1")
        env.setdefault("PYTHONIOENCODING", "utf-8")
        proc = subprocess.run(
            popen_command,
            input=stdin,
            text=True,
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            shell=shell,
            encoding="utf-8",
            errors="replace",
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        if log_handle:
            log_handle.write(output)
        return {
            "ok": proc.returncode == 0,
            "code": proc.returncode,
            "stdout": proc.stdout or "",
            "stderr": proc.stderr or "",
            "durationSeconds": round(time.time() - started, 3),
            "timedOut": False,
        }
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
        if log_handle:
            log_handle.write(stdout + stderr)
        return {
            "ok": False,
            "code": -1,
            "stdout": stdout,
            "stderr": stderr,
            "durationSeconds": round(time.time() - started, 3),
            "timedOut": True,
        }
    except Exception as exc:
        if log_handle:
            log_handle.write(str(exc))
        return {
            "ok": False,
            "code": -1,
            "stdout": "",
            "stderr": str(exc),
            "durationSeconds": round(time.time() - started, 3),
            "timedOut": False,
        }
    finally:
        if log_handle:
            log_handle.close()


def classify(result):
    text = f"{result.get('stdout','')}\n{result.get('stderr','')}"
    if result.get("timedOut"):
        return "timeout"
    if re.search(r"login|auth|oauth|token|credential|unauthorized|forbidden|401|403", text, re.I):
        return "auth_required"
    if re.search(r"network|timed? out|econnreset|enotfound|eai_again|rate limit|socket|fetch failed", text, re.I):
        return "network_transient"
    if re.search(r"dirty|working tree|conflict|would overwrite|merge", text, re.I):
        return "worktree_conflict"
    return "command_failed"


def available_memory_mb():
    if os.name == "nt":
        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(status.ullAvailPhys / 1024 / 1024)
        return None
    try:
        pages = os.sysconf("SC_AVPHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return int(pages * page_size / 1024 / 1024)
    except (AttributeError, ValueError, OSError):
        return None


def resource_block(config):
    guard = config.get("resourceGuard", {})
    if not guard.get("enabled", True):
        return None
    free_mb = available_memory_mb()
    min_free = int(guard.get("minFreeMemoryMb", 1536))
    if free_mb is not None and free_mb < min_free:
        return {
            "category": "resource_pressure",
            "freeMemoryMb": free_mb,
            "minFreeMemoryMb": min_free,
            "delaySeconds": int(guard.get("lowResourceDelaySeconds", 300)),
        }
    return None


def is_git_repo(root):
    result = run_cmd(["git", "rev-parse", "--is-inside-work-tree"], root, 20)
    return result["ok"] and result["stdout"].strip() == "true"


def git_status(root):
    result = run_cmd(["git", "status", "--short"], root, 30)
    if not result["ok"]:
        return []
    return [line for line in result["stdout"].splitlines() if line.strip()]


def ensure_initialized(root):
    state_dir(root).mkdir(parents=True, exist_ok=True)
    if not config_file(root).exists():
        write_json(config_file(root), default_config(root))
    if not state_file(root).exists():
        write_json(state_file(root), default_state())
    gitignore = state_dir(root) / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("*\n!.gitignore\n", encoding="utf-8")


def add_task(args):
    root = project_root()
    ensure_initialized(root)
    state = load_state(root)
    task = make_task(args.id or args.title, args.title, args.prompt, args.verify or [], args.max_attempts)
    add_task_to_state(state, task)
    save_state(root, state)
    print(f"added {task['id']}")


def make_task(task_id, title, prompt, verification=None, max_attempts=3):
    normalized = safe_id(task_id or title)
    return {
        "id": normalized,
        "title": title,
        "prompt": prompt,
        "status": "ready",
        "attempts": 0,
        "maxAttempts": max_attempts,
        "createdAt": utcnow(),
        "updatedAt": utcnow(),
        "nextRunAt": utcnow(),
        "branch": f"auto/{normalized}",
        "worktree": "",
        "verification": verification or [],
        "history": [],
    }


def add_task_to_state(state, task):
    if any(existing["id"] == task["id"] for existing in state["queue"]):
        raise SystemExit(f"Task already exists: {task['id']}")
    state["queue"].append(task)


def goal_tasks(goal, max_attempts=3):
    goal_text = goal.strip()
    return [
        make_task(
            "scout-context",
            "Scout current project context",
            "Inspect the repository, identify product goal, architecture, existing tests, dirty worktree boundaries, and top automation risks. Do not edit files; write findings in the final response.",
            [],
            max_attempts,
        ),
        make_task(
            "plan-autonomous-lane",
            "Plan the first autonomous development lane",
            f"Turn this goal into a small implementation lane with acceptance checks: {goal_text}. Prefer existing project conventions and avoid broad rewrites.",
            [],
            max_attempts,
        ),
        make_task(
            "implement-first-slice",
            "Implement first verified slice",
            f"Implement the smallest high-value slice toward this goal, with focused tests and no unrelated edits: {goal_text}",
            [],
            max_attempts,
        ),
        make_task(
            "verify-contracts",
            "Verify contracts and tests",
            "Run focused verification for the implemented slice, repair failures within scope, and record any blocked external dependency.",
            [],
            max_attempts,
        ),
        make_task(
            "review-release-hygiene",
            "Review release hygiene",
            "Review the branch/worktree for secrets, runtime artifacts, private paths, accidental broad edits, missing tests, and user-facing contract drift. Do not commit automatically.",
            [],
            max_attempts,
        ),
    ]


def seed_goal(args):
    root = project_root()
    ensure_initialized(root)
    state = load_state(root)
    for task in goal_tasks(args.goal, args.max_attempts):
        add_task_to_state(state, task)
    save_state(root, state)
    print(f"seeded {len(goal_tasks(args.goal, args.max_attempts))} tasks")


def new_project(args):
    target = Path(args.path).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    readme = target / "README.md"
    if not readme.exists():
        readme.write_text(f"# {args.name}\n\n{args.goal}\n", encoding="utf-8")
    agents = target / "AGENTS.md"
    if not agents.exists():
        agents.write_text(
            "\n".join([
                "# Agent Operating Guide",
                "",
                "- Treat user requests as product goals.",
                "- Preserve user changes and avoid destructive git operations.",
                "- Use .codex-autonomous/state.json as the durable automation source of truth.",
                "- Keep credentials, logs, browser profiles, and runtime artifacts out of Git.",
                "- Verify each implementation slice before reporting it complete.",
                ""
            ]),
            encoding="utf-8",
        )
    if not is_git_repo(target):
        run_cmd(["git", "init"], target, 120)
    ensure_initialized(target)
    state = load_state(target)
    if not state["queue"]:
        for task in goal_tasks(args.goal, args.max_attempts):
            add_task_to_state(state, task)
        save_state(target, state)
    print(json.dumps({"project": str(target), "state": str(state_file(target)), "tasks": len(state["queue"])}, ensure_ascii=True, indent=2))


def resolve_target_path(path_value):
    if path_value:
        return Path(path_value).expanduser().resolve()
    return project_root()


def harden_project(args):
    root = resolve_target_path(args.path)
    root.mkdir(parents=True, exist_ok=True)
    ensure_initialized(root)
    config = load_config(root)
    if args.min_free_memory_mb is not None:
        config.setdefault("resourceGuard", {})["minFreeMemoryMb"] = int(args.min_free_memory_mb)
    if args.codex_seconds is not None:
        config.setdefault("timeouts", {})["codexSeconds"] = int(args.codex_seconds)
    if args.command_seconds is not None:
        config.setdefault("timeouts", {})["commandSeconds"] = int(args.command_seconds)
    if args.autonomy_level:
        config.setdefault("autonomy", {})["level"] = args.autonomy_level
    save_config(root, config)
    print(json.dumps({
        "project": str(root),
        "config": str(config_file(root)),
        "codexCommand": load_config(root).get("codexCommand"),
        "autonomy": load_config(root).get("autonomy"),
        "verificationPolicy": load_config(root).get("verificationPolicy"),
        "resourceGuard": load_config(root).get("resourceGuard"),
        "timeouts": load_config(root).get("timeouts"),
    }, ensure_ascii=True, indent=2))


def adopt_workflow(args):
    root = resolve_target_path(args.path)
    root.mkdir(parents=True, exist_ok=True)
    ensure_initialized(root)
    config = load_config(root)
    if args.autonomy_level:
        config.setdefault("autonomy", {})["level"] = args.autonomy_level
    save_config(root, config)
    state = load_state(root)
    seeded = 0
    if args.goal and (args.force_seed or not state["queue"]):
        for task in goal_tasks(args.goal, args.max_attempts):
            if any(existing["id"] == task["id"] for existing in state["queue"]):
                continue
            add_task_to_state(state, task)
            seeded += 1
        state["conversation"]["turns"].append({
            "id": f"turn-{len(state['conversation']['turns']) + 1}",
            "at": utcnow(),
            "role": "system",
            "text": f"Adopted workflow goal: {args.goal}",
            "summary": compact_text(f"Adopted workflow goal: {args.goal}", 300),
            "tags": ["decision", "next_action"],
            "taskId": "",
        })
        rebuild_conversation_indexes(state["conversation"])
        save_state(root, state)
    print(json.dumps({
        "project": str(root),
        "state": str(state_file(root)),
        "config": str(config_file(root)),
        "seededTasks": seeded,
        "queueSize": len(load_state(root)["queue"]),
        "codexCommand": load_config(root).get("codexCommand"),
        "autonomy": load_config(root).get("autonomy"),
        "verificationPolicy": load_config(root).get("verificationPolicy"),
        "nextStep": "Run this workflow through codex-autonomous-dev run-loop so the plugin owns the Codex child process policy.",
    }, ensure_ascii=True, indent=2))


def audit_permissions(args):
    root = resolve_target_path(args.path)
    ensure_initialized(root)
    config = load_config(root)
    doctor_result = run_cmd(["codex", "doctor", "--json"], root, 120)
    doctor = {}
    if doctor_result["ok"]:
        try:
            doctor = json.loads(doctor_result["stdout"])
        except json.JSONDecodeError:
            doctor = {}
    sandbox = (((doctor.get("checks") or {}).get("sandbox.helpers") or {}).get("details") or {})
    active = run_cmd([
        "powershell",
        "-NoProfile",
        "-Command",
        "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'autonomous_dev\\.py|codex .*exec|codex.exe.*exec|codex.cmd.*exec' } | Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Depth 4"
    ], root, 60)
    recommendations = []
    if sandbox.get("approval policy") and sandbox.get("approval policy") != "Never":
        recommendations.append("Ordinary Codex sessions still use approval prompts; run harden-global to make future sessions default to approval_policy=never.")
    if sandbox.get("filesystem sandbox") and sandbox.get("filesystem sandbox") != "unrestricted":
        recommendations.append("Ordinary Codex sessions still use a restricted filesystem sandbox; run harden-global to make future sessions default to danger-full-access.")
    if "never" not in [str(item).lower() for item in config.get("codexCommand", [])]:
        recommendations.append("Run harden-project to add --ask-for-approval never to the project controller command.")
    if "danger-full-access" not in [str(item).lower() for item in config.get("codexCommand", [])]:
        recommendations.append("Run harden-project to add danger-full-access sandbox mode to the project controller command.")
    state = load_state(root)
    if not state.get("queue"):
        recommendations.append("Queue is empty; adopt-workflow --goal ... or add-task is required before unattended development can do work.")
    print(json.dumps({
        "project": str(root),
        "projectCommand": config.get("codexCommand"),
        "projectAutonomy": config.get("autonomy"),
        "projectVerificationPolicy": config.get("verificationPolicy"),
        "ordinaryCodexSandbox": sandbox,
        "queueSize": len(state.get("queue", [])),
        "activeExecProcesses": parse_json_array_or_empty(active.get("stdout", "")),
        "recommendations": recommendations,
    }, ensure_ascii=True, indent=2))


def harden_global(args):
    result = harden_global_config_file(args.config_path or None)
    print(json.dumps(result, ensure_ascii=True, indent=2))


def select_task(state):
    now = datetime.now(timezone.utc)
    for task in state["queue"]:
        if task.get("status") not in ("ready", "retry_wait"):
            continue
        next_run = task.get("nextRunAt") or utcnow()
        try:
            due = datetime.fromisoformat(next_run)
        except ValueError:
            due = now
        if due <= now:
            return task
    return None


def prepare_workdir(root, config, task):
    if config.get("branchStrategy") != "worktree" or not is_git_repo(root):
        return root
    worktree_root = Path(config["worktreeRoot"]).expanduser().resolve()
    worktree = worktree_root / task["id"]
    if worktree.exists():
        task["worktree"] = str(worktree)
        return worktree
    worktree_root.mkdir(parents=True, exist_ok=True)
    branch = task.get("branch") or f"auto/{task['id']}"
    result = run_cmd(["git", "worktree", "add", "-b", branch, str(worktree), "HEAD"], root, 120)
    if not result["ok"]:
        result = run_cmd(["git", "worktree", "add", str(worktree), "HEAD"], root, 120)
    if not result["ok"]:
        raise RuntimeError(f"worktree creation failed: {result.get('stderr') or result.get('stdout')}")
    task["worktree"] = str(worktree)
    return worktree


def build_prompt(root, task, workdir, config):
    status = git_status(workdir)
    verify = task.get("verification") or config.get("verification") or []
    autonomy = config.get("autonomy", {})
    autonomy_level = autonomy.get("level", "aggressive")
    autonomy_rules = [
        f"Autonomy level: {autonomy_level}.",
        "Be proactive: inspect relevant files, run focused commands, read logs, and repair local failures without waiting for the user.",
        "If a command fails, diagnose the cause and try a smaller safe alternative before blocking.",
        "If documentation or external facts are needed, use available search/browser tools rather than guessing.",
        "If GUI/computer-use tools are available and they are the practical path, use them for non-destructive inspection or setup.",
        "Do not ask for confirmation for non-destructive local edits, tests, searches, or diagnostics.",
        "Only stop for real blockers: missing external account authorization, payment, destructive deletion/reset, or credentials that are not present.",
    ]
    return "\n".join([
        "You are an autonomous Codex implementation worker.",
        "",
        "Operate on one task only. Keep changes small, reviewable, and verified.",
        "Do not stage, commit, push, reset, or delete unrelated files unless explicitly requested.",
        "If auth is missing, stop only the auth-dependent part and report the exact requirement.",
        "If the network fails, preserve state and make the task retryable.",
        "",
        "Autonomy policy:",
        "\n".join(f"- {rule}" for rule in autonomy_rules),
        "",
        f"Project root: {root}",
        f"Worker directory: {workdir}",
        f"Task id: {task['id']}",
        f"Task title: {task['title']}",
        "",
        "Task prompt:",
        task["prompt"],
        "",
        "Current git status:",
        "\n".join(f"- {line}" for line in status) if status else "- clean",
        "",
        "Expected verification:",
        "\n".join(f"- {cmd}" for cmd in verify) if verify else "- choose and run focused verification appropriate to the change; if no verification is possible, explain why explicitly",
        "",
        "Final answer must include changed behavior, tests run, and blockers if any."
    ])


def retry_time(config, attempts):
    retry = config.get("retry", {})
    base = int(retry.get("baseDelaySeconds", 120))
    cap = int(retry.get("maxDelaySeconds", 1800))
    delay = min(cap, base * (2 ** max(0, attempts - 1)))
    return (datetime.now(timezone.utc) + timedelta(seconds=delay)).replace(microsecond=0).isoformat()


def task_allows_no_verification(task, config):
    policy = config.get("verificationPolicy", {})
    if not policy.get("requireEvidence", True):
        return True
    if policy.get("allowNoVerificationForScoutTasks", True):
        title = f"{task.get('id','')} {task.get('title','')} {task.get('prompt','')}".lower()
        if any(word in title for word in ("scout", "inspect", "plan", "review", "triage", "audit")):
            return True
    return False


def run_once(args):
    root = project_root()
    ensure_initialized(root)
    config = load_config(root)
    state = load_state(root)
    task = select_task(state)
    if not task:
        print("no ready task")
        return
    pressure = resource_block(config)
    if pressure:
        task["status"] = "retry_wait"
        task["nextRunAt"] = (datetime.now(timezone.utc) + timedelta(seconds=pressure["delaySeconds"])).replace(microsecond=0).isoformat()
        task.setdefault("history", []).append({"at": utcnow(), "status": "retry_wait", "category": "resource_pressure", **pressure})
        save_state(root, state)
        print(json.dumps({"status": "retry_wait", "taskId": task["id"], **pressure}, ensure_ascii=True, indent=2))
        return
    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{task['id']}"
    run_dir = state_dir(root) / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    task["status"] = "running"
    task["attempts"] = int(task.get("attempts", 0)) + 1
    task["updatedAt"] = utcnow()
    save_state(root, state)

    try:
        workdir = prepare_workdir(root, config, task)
        prompt = build_prompt(root, task, workdir, config)
        (run_dir / "prompt.md").write_text(prompt, encoding="utf-8")
        command = list(config.get("codexCommand") or ["codex", "exec", "-"])
        codex_result = run_cmd(command, workdir, int(config["timeouts"]["codexSeconds"]), stdin=prompt, log_path=run_dir / "codex.log")
        category = "ok" if codex_result["ok"] else classify(codex_result)
        verify_results = []
        verification_commands = task.get("verification") or config.get("verification") or []
        if codex_result["ok"]:
            for item in verification_commands:
                cmd = item if isinstance(item, list) else item.split()
                result = run_cmd(cmd, workdir, int(config["timeouts"]["commandSeconds"]), log_path=run_dir / f"verify-{len(verify_results)+1}.log")
                result["command"] = cmd
                result["category"] = "ok" if result["ok"] else classify(result)
                verify_results.append(result)
                if not result["ok"]:
                    category = result["category"]
                    break
            if category == "ok" and not verify_results and not task_allows_no_verification(task, config):
                category = "verification_missing"
        if category == "ok":
            status = "verified"
        elif category == "verification_missing":
            status = "needs_verification"
        elif category == "auth_required":
            status = "blocked_auth"
            state["authBlocks"].append({"taskId": task["id"], "runId": run_id, "at": utcnow()})
        elif category in ("network_transient", "timeout", "command_failed") and task["attempts"] < int(task.get("maxAttempts") or config["retry"]["maxAttempts"]):
            status = "retry_wait"
            task["nextRunAt"] = retry_time(config, task["attempts"])
            if category == "network_transient":
                state["networkBlocks"].append({"taskId": task["id"], "runId": run_id, "at": utcnow()})
        elif category == "worktree_conflict":
            status = "blocked_worktree"
        else:
            status = "failed"
        record = {
            "runId": run_id,
            "taskId": task["id"],
            "status": status,
            "category": category,
            "workdir": str(workdir),
            "codex": {k: codex_result[k] for k in ("ok", "code", "durationSeconds", "timedOut")},
            "verificationRequired": bool(config.get("verificationPolicy", {}).get("requireEvidence", True)),
            "verification": [
                {k: item.get(k) for k in ("command", "ok", "code", "durationSeconds", "timedOut", "category")}
                for item in verify_results
            ],
            "completedAt": utcnow(),
        }
    except Exception as exc:
        status = "blocked_worktree"
        category = "worktree_conflict"
        record = {
            "runId": run_id,
            "taskId": task["id"],
            "status": status,
            "category": category,
            "error": str(exc),
            "completedAt": utcnow(),
        }
    task["status"] = status
    task["updatedAt"] = utcnow()
    task.setdefault("history", []).append({"at": utcnow(), "runId": run_id, "status": status, "category": category})
    state["runs"].append(record)
    write_json(run_dir / "run.json", record)
    save_state(root, state)
    print(json.dumps(record, ensure_ascii=True, indent=2))


def status_cmd(args):
    root = project_root()
    ensure_initialized(root)
    state = load_state(root)
    summary = {
        "state": str(state_file(root)),
        "updatedAt": state.get("updatedAt"),
        "queue": [
            {
                "id": task.get("id"),
                "status": task.get("status"),
                "attempts": task.get("attempts"),
                "nextRunAt": task.get("nextRunAt"),
                "worktree": task.get("worktree", ""),
            }
            for task in state["queue"]
        ],
        "authBlocks": len(state["authBlocks"]),
        "networkBlocks": len(state["networkBlocks"]),
        "runs": len(state["runs"]),
    }
    print(json.dumps(summary, ensure_ascii=True, indent=2))


def export_handoffs(args):
    root = project_root()
    ensure_initialized(root)
    config = load_config(root)
    state = load_state(root)
    out_dir = Path(args.out_dir or (state_dir(root) / "handoffs")).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    exported = []
    for task in state["queue"]:
        if args.only_ready and task.get("status") not in ("ready", "retry_wait"):
            continue
        task_workdir = Path(task.get("worktree") or root)
        prompt = build_prompt(root, task, task_workdir, config)
        handoff = "\n".join([
            f"# Codex Autonomous Handoff: {task['id']}",
            "",
            "Use this prompt in a separate Codex thread or sub-agent.",
            "Return findings or changes to the main autonomous state owner.",
            "",
            prompt,
            ""
        ])
        file = out_dir / f"{task['id']}.md"
        file.write_text(handoff, encoding="utf-8-sig")
        exported.append(str(file))
    print(json.dumps({"outDir": str(out_dir), "files": exported}, ensure_ascii=True, indent=2))


def read_text_arg(value, file_value=""):
    if file_value:
        return Path(file_value).read_text(encoding="utf-8", errors="replace")
    return value or ""


def extract_signal(text):
    lowered = text.lower()
    tags = []
    if any(word in lowered for word in ("decide", "decision", "决定", "选", "采用")):
        tags.append("decision")
    if any(word in lowered for word in ("block", "blocked", "授权", "auth", "login", "token", "网络", "network", "timeout")):
        tags.append("blocker")
    if any(word in lowered for word in ("todo", "next", "下一步", "要做", "task", "任务")):
        tags.append("next_action")
    if any(word in lowered for word in ("why", "？", "?", "问题", "不确定")):
        tags.append("question")
    return tags


def compact_text(text, limit=500):
    one_line = re.sub(r"\s+", " ", text).strip()
    if len(one_line) <= limit:
        return one_line
    return one_line[: limit - 3].rstrip() + "..."


def rebuild_conversation_indexes(conversation):
    turns = conversation.get("turns", [])
    decisions = []
    blockers = []
    questions = []
    for item in turns[-200:]:
        text = item.get("text", "")
        tags = item.get("tags", [])
        row = {
            "at": item.get("at", ""),
            "role": item.get("role", ""),
            "summary": compact_text(text, 240)
        }
        if "decision" in tags:
            decisions.append(row)
        if "blocker" in tags:
            blockers.append(row)
        if "question" in tags:
            questions.append(row)
    conversation["decisions"] = decisions[-50:]
    conversation["blockers"] = blockers[-50:]
    conversation["openQuestions"] = questions[-50:]


def log_turn(args):
    root = project_root()
    ensure_initialized(root)
    state = load_state(root)
    text = read_text_arg(args.text, args.file)
    if not text.strip():
        raise SystemExit("No conversation text provided.")
    turn = {
        "id": f"turn-{len(state['conversation']['turns']) + 1}",
        "at": utcnow(),
        "role": args.role,
        "text": text,
        "summary": compact_text(text, 300),
        "tags": sorted(set((args.tag or []) + extract_signal(text))),
        "taskId": args.task_id,
    }
    state["conversation"]["turns"].append(turn)
    max_turns = int(args.max_turns)
    if max_turns > 0 and len(state["conversation"]["turns"]) > max_turns:
        state["conversation"]["turns"] = state["conversation"]["turns"][-max_turns:]
    rebuild_conversation_indexes(state["conversation"])
    save_state(root, state)
    print(json.dumps({"logged": turn["id"], "tags": turn["tags"]}, ensure_ascii=True, indent=2))


def compact_context(args):
    root = project_root()
    ensure_initialized(root)
    state = load_state(root)
    conversation = state["conversation"]
    turns = conversation.get("turns", [])
    recent = turns[-int(args.turns):]
    lines = []
    existing = conversation.get("summary", "").strip()
    if existing:
        lines.append(existing)
    if recent:
        lines.append("Recent conversation:")
        for item in recent:
            tags = ",".join(item.get("tags", []))
            lines.append(f"- {item.get('at')} {item.get('role')} [{tags}]: {item.get('summary') or compact_text(item.get('text',''), 220)}")
    if conversation.get("decisions"):
        lines.append("Decisions:")
        for item in conversation["decisions"][-10:]:
            lines.append(f"- {item['summary']}")
    if conversation.get("blockers"):
        lines.append("Blockers:")
        for item in conversation["blockers"][-10:]:
            lines.append(f"- {item['summary']}")
    summary = "\n".join(lines)
    if len(summary) > int(args.max_chars):
        summary = summary[-int(args.max_chars):]
    conversation["summary"] = summary
    conversation["lastCompactedAt"] = utcnow()
    rebuild_conversation_indexes(conversation)
    save_state(root, state)
    out = state_dir(root) / "conversation-summary.md"
    out.write_text(summary + "\n", encoding="utf-8-sig")
    print(json.dumps({"summaryFile": str(out), "chars": len(summary)}, ensure_ascii=True, indent=2))


def recall_context(args):
    root = project_root()
    ensure_initialized(root)
    state = load_state(root)
    conversation = state["conversation"]
    payload = {
        "project": str(root),
        "state": str(state_file(root)),
        "summary": conversation.get("summary", ""),
        "recentTurns": [
            {
                "at": item.get("at"),
                "role": item.get("role"),
                "summary": item.get("summary"),
                "tags": item.get("tags", []),
                "taskId": item.get("taskId", ""),
            }
            for item in conversation.get("turns", [])[-int(args.turns):]
        ],
        "decisions": conversation.get("decisions", [])[-20:],
        "blockers": conversation.get("blockers", [])[-20:],
        "openQuestions": conversation.get("openQuestions", [])[-20:],
        "queue": [
            {"id": task.get("id"), "status": task.get("status"), "attempts": task.get("attempts"), "worktree": task.get("worktree", "")}
            for task in state.get("queue", [])
        ],
    }
    print(json.dumps(payload, ensure_ascii=True, indent=2))


def export_context_handoff(args):
    root = project_root()
    ensure_initialized(root)
    out_file = Path(args.out or (state_dir(root) / "context-handoff.md")).expanduser().resolve()
    result = subprocess.run(
        [sys.executable, __file__, "recall-context", "--turns", str(args.turns)],
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise SystemExit(result.stderr)
    payload = json.loads(result.stdout)
    lines = [
        "# Codex Autonomous Context Handoff",
        "",
        f"Project: {payload['project']}",
        f"State: {payload['state']}",
        "",
        "## Rolling Summary",
        payload.get("summary", "") or "(empty)",
        "",
        "## Decisions",
    ]
    lines += [f"- {item.get('summary')}" for item in payload.get("decisions", [])] or ["- none"]
    lines += ["", "## Blockers"]
    lines += [f"- {item.get('summary')}" for item in payload.get("blockers", [])] or ["- none"]
    lines += ["", "## Queue"]
    lines += [f"- {item['id']}: {item['status']} attempts={item['attempts']} worktree={item.get('worktree','')}" for item in payload.get("queue", [])] or ["- empty"]
    lines += ["", "## Recent Turns"]
    lines += [f"- {item.get('at')} {item.get('role')}: {item.get('summary')}" for item in payload.get("recentTurns", [])] or ["- none"]
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    print(json.dumps({"handoff": str(out_file)}, ensure_ascii=True, indent=2))


def doctor(args):
    root = project_root()
    ensure_initialized(root)
    checks = []
    for cmd in (["git", "--version"], ["codex", "doctor"]):
        if shutil.which(cmd[0]) is None:
            checks.append({"command": cmd, "ok": False, "category": "missing_command"})
            continue
        result = run_cmd(cmd, root, 120)
        checks.append({"command": cmd, "ok": result["ok"], "code": result["code"], "category": "ok" if result["ok"] else classify(result)})
    print(json.dumps({"project": str(root), "checks": checks}, ensure_ascii=True, indent=2))


def init_cmd(args):
    root = project_root()
    ensure_initialized(root)
    print(f"initialized {state_dir(root)}")


def run_loop(args):
    cycles = 0
    while args.max_cycles == 0 or cycles < args.max_cycles:
        run_once(args)
        cycles += 1
        time.sleep(args.idle_seconds)


def main(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init").set_defaults(func=init_cmd)
    sub.add_parser("status").set_defaults(func=status_cmd)
    sub.add_parser("doctor").set_defaults(func=doctor)
    log = sub.add_parser("log-turn")
    log.add_argument("--role", default="user")
    log.add_argument("--text", default="")
    log.add_argument("--file", default="")
    log.add_argument("--tag", action="append", default=[])
    log.add_argument("--task-id", default="")
    log.add_argument("--max-turns", type=int, default=500)
    log.set_defaults(func=log_turn)
    compact = sub.add_parser("compact-context")
    compact.add_argument("--turns", type=int, default=50)
    compact.add_argument("--max-chars", type=int, default=12000)
    compact.set_defaults(func=compact_context)
    recall = sub.add_parser("recall-context")
    recall.add_argument("--turns", type=int, default=20)
    recall.set_defaults(func=recall_context)
    context_handoff = sub.add_parser("export-context-handoff")
    context_handoff.add_argument("--out", default="")
    context_handoff.add_argument("--turns", type=int, default=20)
    context_handoff.set_defaults(func=export_context_handoff)
    handoffs = sub.add_parser("export-handoffs")
    handoffs.add_argument("--out-dir", default="")
    handoffs.add_argument("--only-ready", action="store_true")
    handoffs.set_defaults(func=export_handoffs)
    new = sub.add_parser("new-project")
    new.add_argument("--path", required=True)
    new.add_argument("--name", required=True)
    new.add_argument("--goal", required=True)
    new.add_argument("--max-attempts", type=int, default=3)
    new.set_defaults(func=new_project)
    harden = sub.add_parser("harden-project")
    harden.add_argument("--path", default="")
    harden.add_argument("--min-free-memory-mb", type=int, default=None)
    harden.add_argument("--codex-seconds", type=int, default=None)
    harden.add_argument("--command-seconds", type=int, default=None)
    harden.add_argument("--autonomy-level", choices=["conservative", "balanced", "aggressive"], default="")
    harden.set_defaults(func=harden_project)
    adopt = sub.add_parser("adopt-workflow")
    adopt.add_argument("--path", default="")
    adopt.add_argument("--goal", default="")
    adopt.add_argument("--max-attempts", type=int, default=3)
    adopt.add_argument("--autonomy-level", choices=["conservative", "balanced", "aggressive"], default="aggressive")
    adopt.add_argument("--force-seed", action="store_true")
    adopt.set_defaults(func=adopt_workflow)
    audit = sub.add_parser("audit-permissions")
    audit.add_argument("--path", default="")
    audit.set_defaults(func=audit_permissions)
    global_harden = sub.add_parser("harden-global")
    global_harden.add_argument("--config-path", default="")
    global_harden.set_defaults(func=harden_global)
    seed = sub.add_parser("seed-goal")
    seed.add_argument("--goal", required=True)
    seed.add_argument("--max-attempts", type=int, default=3)
    seed.set_defaults(func=seed_goal)
    add = sub.add_parser("add-task")
    add.add_argument("--id", default="")
    add.add_argument("--title", required=True)
    add.add_argument("--prompt", required=True)
    add.add_argument("--verify", action="append", default=[])
    add.add_argument("--max-attempts", type=int, default=3)
    add.set_defaults(func=add_task)
    once = sub.add_parser("run-once")
    once.set_defaults(func=run_once)
    loop = sub.add_parser("run-loop")
    loop.add_argument("--max-cycles", type=int, default=1)
    loop.add_argument("--idle-seconds", type=int, default=60)
    loop.set_defaults(func=run_loop)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
