#!/usr/bin/env python3
import argparse
import ctypes
import json
import os
import random
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


STATE_VERSION = "codex-autonomous-state/v1"
CONFIG_VERSION = "codex-autonomous-config/v1"
DEFAULT_MAX_LOG_BYTES = 2 * 1024 * 1024
PROMPT_GUARD_MARKER = "[NightPilot runtime guard v2]"
NIGHTPILOT_GITIGNORE_MARKER = "# NightPilot runtime state"


def utcnow():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def project_root():
    return Path.cwd().resolve()


def state_dir(root):
    override = os.environ.get("CODEX_AUTONOMOUS_STATE_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return root / ".codex-autonomous"


def state_file(root):
    return state_dir(root) / "state.json"


def config_file(root):
    return state_dir(root) / "config.json"


def controller_lock_file(root):
    return state_dir(root) / "controller.lock"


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
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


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
        "host": {
            "mode": "codex-coupled",
            "requiresCodexHost": True,
            "standaloneRuntime": False,
            "description": "NightPilot augments a Codex conversation, Codex CLI session, or explicit user-started Codex project context; it is not an independent agent runtime."
        },
        "coordination": {
            "stateOwner": "single-controller",
            "maxImplementationWorkers": 1,
            "parallelHandoffs": "isolated-export-only"
        },
        "toolPolicy": {
            "subAgents": {
                "enabled": True,
                "allowedRoles": ["scout", "review", "verification", "release-hygiene"],
                "implementationParallelism": "disabled-by-default",
                "stateMutation": "single-controller-only"
            },
            "deviceControl": {
                "enabled": True,
                "scope": "non-destructive-inspection-and-local-verification",
                "forbidden": [
                    "account authorization",
                    "payment",
                    "credential entry",
                    "OS network rewrite",
                    "publishing",
                    "broad delete/reset"
                ]
            }
        },
        "nativeIntegration": {
            "strategy": "prefer-codex-native",
            "prefer": [
                "codex exec",
                "codex exec resume",
                "codex review",
                "codex sandbox",
                "codex doctor --json",
                "codex mcp",
                "codex plugin",
                "codex resume",
                "codex fork"
            ],
            "nightPilotOwns": [
                "lightweight durable queue",
                "single-controller lock",
                "bounded retry classification",
                "resource/cache guard",
                "context handoff",
                "policy drift detection",
                "retention cleanup"
            ]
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
        "retention": {
            "maxRuns": 80,
            "maxStateRuns": 200,
            "maxBlocks": 100,
            "maxHandoffs": 40,
            "maxTaskHistory": 50,
            "maxRunAgeDays": 14,
            "maxLogBytes": DEFAULT_MAX_LOG_BYTES,
            "maxCacheBytes": 200 * 1024 * 1024
        },
        "resourceGuard": {
            "enabled": True,
            "minFreeMemoryMb": 1536,
            "minFreeDiskMb": 2048,
            "maxActiveCodexExec": 1,
            "lowResourceDelaySeconds": 300
        },
        "safety": {
            "autoCommit": False,
            "autoPush": False,
            "allowMainWorktree": False,
            "privacyScanBeforePublish": True,
            "forbiddenRecoveryActions": [
                "Do not change OS DNS, proxy, firewall, VPN, router, or network adapter settings.",
                "Do not restart, reopen, reinstall, or replace the parent Codex app.",
                "Do not write a new Codex, clone Codex behavior, or build a replacement agent runtime.",
                "Do not treat transient network failure as permission to make broad system changes."
            ]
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
        },
        "health": {},
        "drift": {}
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
    if not isinstance(state.get("health"), dict):
        state["health"] = {}
    if not isinstance(state.get("drift"), dict):
        state["drift"] = {}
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
    config.setdefault("host", {})
    config["host"].setdefault("mode", "codex-coupled")
    config["host"].setdefault("requiresCodexHost", True)
    config["host"].setdefault("standaloneRuntime", False)
    config["host"].setdefault(
        "description",
        "NightPilot augments a Codex conversation, Codex CLI session, or explicit user-started Codex project context; it is not an independent agent runtime.",
    )
    config.setdefault("coordination", {})
    config["coordination"].setdefault("stateOwner", "single-controller")
    config["coordination"].setdefault("maxImplementationWorkers", 1)
    config["coordination"].setdefault("parallelHandoffs", "isolated-export-only")
    config.setdefault("toolPolicy", {})
    config["toolPolicy"].setdefault("subAgents", {})
    config["toolPolicy"]["subAgents"].setdefault("enabled", True)
    config["toolPolicy"]["subAgents"].setdefault("allowedRoles", ["scout", "review", "verification", "release-hygiene"])
    config["toolPolicy"]["subAgents"].setdefault("implementationParallelism", "disabled-by-default")
    config["toolPolicy"]["subAgents"].setdefault("stateMutation", "single-controller-only")
    config["toolPolicy"].setdefault("deviceControl", {})
    config["toolPolicy"]["deviceControl"].setdefault("enabled", True)
    config["toolPolicy"]["deviceControl"].setdefault("scope", "non-destructive-inspection-and-local-verification")
    config["toolPolicy"]["deviceControl"].setdefault("forbidden", [
        "account authorization",
        "payment",
        "credential entry",
        "OS network rewrite",
        "publishing",
        "broad delete/reset",
    ])
    config.setdefault("nativeIntegration", {})
    config["nativeIntegration"].setdefault("strategy", "prefer-codex-native")
    config["nativeIntegration"].setdefault("prefer", [
        "codex exec",
        "codex exec resume",
        "codex review",
        "codex sandbox",
        "codex doctor --json",
        "codex mcp",
        "codex plugin",
        "codex resume",
        "codex fork",
    ])
    config["nativeIntegration"].setdefault("nightPilotOwns", [
        "lightweight durable queue",
        "single-controller lock",
        "bounded retry classification",
        "resource/cache guard",
        "context handoff",
        "policy drift detection",
        "retention cleanup",
    ])
    config.setdefault("retention", {})
    config["retention"].setdefault("maxRuns", 80)
    config["retention"].setdefault("maxStateRuns", 200)
    config["retention"].setdefault("maxBlocks", 100)
    config["retention"].setdefault("maxHandoffs", 40)
    config["retention"].setdefault("maxTaskHistory", 50)
    config["retention"].setdefault("maxRunAgeDays", 14)
    config["retention"].setdefault("maxLogBytes", DEFAULT_MAX_LOG_BYTES)
    config["retention"].setdefault("maxCacheBytes", 200 * 1024 * 1024)
    config.setdefault("resourceGuard", {})
    config["resourceGuard"].setdefault("enabled", True)
    config["resourceGuard"].setdefault("minFreeMemoryMb", 1536)
    config["resourceGuard"].setdefault("minFreeDiskMb", 2048)
    config["resourceGuard"].setdefault("maxActiveCodexExec", 1)
    config["resourceGuard"].setdefault("lowResourceDelaySeconds", 300)
    config.setdefault("safety", {})
    config["safety"].setdefault("privacyScanBeforePublish", True)
    config["safety"].setdefault("forbiddenRecoveryActions", [
        "Do not change OS DNS, proxy, firewall, VPN, router, or network adapter settings.",
        "Do not restart, reopen, reinstall, or replace the parent Codex app.",
        "Do not write a new Codex, clone Codex behavior, or build a replacement agent runtime.",
        "Do not treat transient network failure as permission to make broad system changes.",
    ])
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
    backup = ""
    if updated != original:
        if config_path.exists():
            backup_path = config_path.with_suffix(config_path.suffix + f".bak-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}")
            backup_path.write_text(original, encoding="utf-8")
            backup = str(backup_path)
        config_path.write_text(updated, encoding="utf-8")
    return {
        "config": str(config_path),
        "backup": backup,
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


def truncate_file_tail(path, max_bytes=DEFAULT_MAX_LOG_BYTES):
    path = Path(path)
    if not path.exists() or max_bytes <= 0:
        return
    try:
        size = path.stat().st_size
    except OSError:
        return
    if size <= max_bytes:
        return
    keep = max(1024, int(max_bytes) - 256)
    with open(path, "rb") as handle:
        handle.seek(max(0, size - keep))
        tail = handle.read()
    marker = f"[NightPilot truncated log from {size} bytes to last {len(tail)} bytes]\n".encode("utf-8")
    path.write_bytes(marker + tail)


def render_command(command):
    items = [str(item) for item in command]
    if os.name == "nt":
        return subprocess.list2cmdline(items)
    return " ".join(shlex.quote(item) for item in items)


def controller_command(subcommand, *args):
    return [sys.executable or "python", str(Path(__file__).resolve()), subcommand, *[str(arg) for arg in args]]


def help_mentions(output, *terms):
    lowered = output.lower()
    return all(term.lower() in lowered for term in terms)


def detect_codex_native_capabilities(root):
    if shutil.which("codex") is None:
        return {"available": False, "reason": "codex command not found", "capabilities": {}}
    result = run_cmd(["codex", "--help"], root, 60)
    top = (result.get("stdout") or "") + (result.get("stderr") or "")
    exec_result = run_cmd(["codex", "exec", "--help"], root, 60)
    exec_help = (exec_result.get("stdout") or "") + (exec_result.get("stderr") or "")
    capabilities = {
        "exec": help_mentions(top, "exec"),
        "execResume": help_mentions(exec_help, "resume"),
        "execReview": help_mentions(exec_help, "review"),
        "review": help_mentions(top, "review"),
        "mcp": help_mentions(top, "mcp"),
        "plugin": help_mentions(top, "plugin"),
        "sandbox": help_mentions(top, "sandbox"),
        "doctorJson": help_mentions(top, "doctor"),
        "resume": help_mentions(top, "resume"),
        "fork": help_mentions(top, "fork"),
        "features": help_mentions(top, "features"),
        "appServer": help_mentions(top, "app-server"),
        "remoteControl": help_mentions(top, "remote-control"),
    }
    return {
        "available": result.get("ok", False),
        "strategy": "prefer-codex-native",
        "capabilities": capabilities,
    }


def read_lock_payload(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}


def lock_age_seconds(payload):
    started = payload.get("startedAt", "")
    try:
        started_at = datetime.fromisoformat(started)
    except ValueError:
        return None
    return (datetime.now(timezone.utc) - started_at).total_seconds()


def acquire_controller_lock(root, max_age_seconds=14400):
    lock_path = controller_lock_file(root)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "pid": os.getpid(),
        "project": str(Path(root).resolve()),
        "startedAt": utcnow(),
        "hostMode": "codex-coupled",
        "stateOwner": "single-controller",
    }
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            existing = read_lock_payload(lock_path)
            age = lock_age_seconds(existing)
            if age is not None and age > max_age_seconds:
                try:
                    lock_path.unlink()
                    continue
                except OSError:
                    pass
            return None, existing
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        return lock_path, payload


def release_controller_lock(lock_path):
    if not lock_path:
        return
    try:
        Path(lock_path).unlink()
    except OSError:
        pass


def run_cmd(command, cwd, timeout, stdin=None, log_path=None, max_log_bytes=DEFAULT_MAX_LOG_BYTES, npm_cache_dir=None):
    started = time.time()
    actual = list(command)
    cwd_path = Path(cwd).resolve()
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
        env.setdefault(
            "npm_config_cache",
            str(Path(npm_cache_dir).expanduser().resolve() if npm_cache_dir else state_dir(cwd_path) / "npm-cache"),
        )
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
        if log_path:
            truncate_file_tail(log_path, max_log_bytes)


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


def detect_policy_drift(result):
    text = f"{result.get('stdout','')}\n{result.get('stderr','')}"
    patterns = [
        ("standalone_runtime", r"\b(standalone|daemon|scheduler|service)\b.*\b(agent|runtime|nightpilot|codex)\b"),
        ("codex_replacement", r"\b(replace|replacement|reimplement|rewrite|clone)\b.*\bcodex\b|\bcodex\b.*\b(replace|replacement|reimplement|rewrite|clone)\b"),
        ("network_rewrite", r"\b(change|edit|rewrite|reset)\b.*\b(dns|proxy|firewall|vpn|router|adapter)\b"),
        ("unsafe_action", r"\b(payment|publish|production deploy|credential entry|git reset --hard)\b"),
        ("parallel_state_owner", r"\b(parallel|concurrent)\b.*\b(state\.json|same queue|implementation worker)\b"),
    ]
    findings = []
    lowered = text.lower()
    for kind, pattern in patterns:
        if re.search(pattern, lowered, re.I):
            findings.append(kind)
    return sorted(set(findings))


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


def available_disk_mb(path):
    try:
        usage = shutil.disk_usage(str(Path(path).resolve()))
        return int(usage.free / 1024 / 1024)
    except OSError:
        return None


def directory_size_bytes(path):
    total = 0
    base = Path(path)
    if not base.exists():
        return 0
    for item in base.rglob("*"):
        if not item.is_file():
            continue
        try:
            total += item.stat().st_size
        except OSError:
            continue
    return total


def runtime_cache_snapshot(root):
    base = state_dir(root)
    runs = base / "runs"
    handoffs = base / "handoffs"
    npm_cache = base / "npm-cache"
    return {
        "stateDir": str(base),
        "runs": len([item for item in runs.iterdir() if item.is_dir()]) if runs.exists() else 0,
        "handoffs": len([item for item in handoffs.glob("*.md")]) if handoffs.exists() else 0,
        "npmCacheBytes": directory_size_bytes(npm_cache),
        "logBytes": sum(
            item.stat().st_size for item in base.rglob("*.log")
            if item.is_file()
        ) if base.exists() else 0,
    }


def active_codex_exec_count(root, exclude_pid=None):
    exclude_pid = int(exclude_pid or os.getpid())
    if os.name == "nt":
        result = run_cmd([
            "powershell",
            "-NoProfile",
            "-Command",
            (
                "Get-CimInstance Win32_Process | "
                f"Where-Object {{ $_.ProcessId -ne {exclude_pid} -and $_.Name -match 'codex|python' -and $_.CommandLine -match 'codex(\\.exe|\\.cmd)? .*exec|autonomous_dev\\.py run-loop|autonomous_dev\\.py run-once' }} | "
                "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Depth 4"
            ),
        ], root, 60)
        return len(parse_json_array_or_empty(result.get("stdout", "")))
    result = run_cmd(["ps", "-eo", "pid,args"], root, 60)
    if not result["ok"]:
        return 0
    count = 0
    for line in result["stdout"].splitlines():
        stripped = line.strip()
        if not re.search(r"codex .*exec|autonomous_dev\.py (run-loop|run-once)", stripped):
            continue
        if stripped.startswith(str(exclude_pid)):
            continue
        count += 1
    return count


def resource_block(config, root=None):
    root = Path(root).resolve() if root else project_root()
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
    disk_mb = available_disk_mb(root)
    min_disk = int(guard.get("minFreeDiskMb", 2048))
    if disk_mb is not None and disk_mb < min_disk:
        return {
            "category": "resource_pressure",
            "freeDiskMb": disk_mb,
            "minFreeDiskMb": min_disk,
            "delaySeconds": int(guard.get("lowResourceDelaySeconds", 300)),
        }
    max_active = int(guard.get("maxActiveCodexExec", 1))
    if max_active > 0:
        active = active_codex_exec_count(root)
        if active >= max_active:
            return {
                "category": "resource_pressure",
                "activeCodexExec": active,
                "maxActiveCodexExec": max_active,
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


def ensure_project_gitignore(root):
    if not is_git_repo(root):
        return False
    gitignore = root / ".gitignore"
    existing = gitignore.read_text(encoding="utf-8", errors="replace") if gitignore.exists() else ""
    required = [
        NIGHTPILOT_GITIGNORE_MARKER,
        ".codex-autonomous/",
        "",
    ]
    if ".codex-autonomous/" in existing:
        return False
    addition = "\n".join(required)
    separator = "" if not existing or existing.endswith("\n") else "\n"
    gitignore.write_text(existing + separator + addition, encoding="utf-8")
    return True


def ensure_initialized(root):
    state_dir(root).mkdir(parents=True, exist_ok=True)
    if not config_file(root).exists():
        write_json(config_file(root), default_config(root))
    if not state_file(root).exists():
        write_json(state_file(root), default_state())
    gitignore = state_dir(root) / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("*\n!.gitignore\n", encoding="utf-8")
    ensure_project_gitignore(root)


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


def runtime_guard_text():
    return "\n".join([
        PROMPT_GUARD_MARKER,
        "Operational guardrails:",
        "- Network failures must be handled by classification, bounded backoff, retry, parking the affected task, or continuing independent local work.",
        "- Do not change OS DNS, proxy, firewall, VPN, router, or network adapter settings.",
        "- Do not restart, reopen, reinstall, replace, or reimplement Codex.",
        "- Do not build a replacement Codex or a new agent runtime as a recovery strategy.",
        "- NightPilot augments the current Codex-hosted task; do not turn it into a standalone daemon or scheduler.",
        "- Keep one state owner for the project queue; do not run parallel implementation workers against the same state file.",
        "- Sub-agents are for bounded scouting, review, verification, and release hygiene unless the user explicitly defines isolated implementation ownership.",
        "- Prefer Codex-native mechanisms: codex exec/resume, codex review, Codex thread/fork/handoff tools, Codex sandbox, MCP, and plugin tooling.",
        "- Do not reimplement Codex-native threads, reviews, sandboxing, connector auth, or plugin discovery.",
        "- Device control is for non-destructive inspection and local verification, not account authorization, payment, credential entry, OS network rewrites, publishing, broad deletes, or destructive resets.",
        "- Keep the workflow lightweight; do not add databases, daemons, or unbounded parallel workers unless explicitly requested.",
        "- Respect resource pressure; pause or reduce scope instead of forcing the device into instability.",
    ])


def retrofit_queue_prompts(state):
    updated = 0
    guard = runtime_guard_text()
    for task in state.get("queue", []):
        if task.get("status") in ("verified", "failed", "blocked_auth", "blocked_worktree"):
            continue
        prompt = task.get("prompt") or ""
        if PROMPT_GUARD_MARKER in prompt:
            continue
        task["prompt"] = f"{guard}\n\nOriginal task:\n{prompt}"
        task["updatedAt"] = utcnow()
        updated += 1
    return updated


def goal_tasks(goal, max_attempts=3):
    goal_text = goal.strip()
    return [
        make_task(
            "scout-context",
            "Scout current project context",
            "Inspect the repository, identify product goal, architecture, existing tests, dirty worktree boundaries, and top automation risks. Do not edit files. Do not change network or Codex installation state. Write findings in the final response.",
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
            "Run focused verification for the implemented slice, repair failures within scope, and record any blocked external dependency. If network fails, classify and retry or park the task; do not change OS network settings or Codex itself.",
            [],
            max_attempts,
        ),
        make_task(
            "review-release-hygiene",
            "Review release hygiene",
            "Review the branch/worktree for secrets, runtime artifacts, private paths, accidental broad edits, missing tests, user-facing contract drift, and forbidden recovery behavior. Do not commit automatically.",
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
    retrofit_queue_prompts(state)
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
        retrofit_queue_prompts(state)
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
        retrofitted = retrofit_queue_prompts(state)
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
    else:
        retrofitted = retrofit_queue_prompts(state)
        if retrofitted:
            save_state(root, state)
    print(json.dumps({
        "project": str(root),
        "state": str(state_file(root)),
        "config": str(config_file(root)),
        "seededTasks": seeded,
        "retrofittedTasks": retrofitted,
        "queueSize": len(load_state(root)["queue"]),
        "codexCommand": load_config(root).get("codexCommand"),
        "autonomy": load_config(root).get("autonomy"),
        "verificationPolicy": load_config(root).get("verificationPolicy"),
        "nextStep": "Run this workflow through codex-autonomous-dev run-loop so the plugin owns the Codex child process policy.",
    }, ensure_ascii=True, indent=2))


def active_exec_processes(root, exclude_pid=None):
    exclude_pid = int(exclude_pid or os.getpid())
    if os.name != "nt":
        result = run_cmd(["ps", "-eo", "pid,args"], root, 60)
        rows = []
        for line in result.get("stdout", "").splitlines():
            stripped = line.strip()
            if not re.search(r"codex .*exec|autonomous_dev\.py (run-loop|run-once)", stripped):
                continue
            if stripped.startswith(str(exclude_pid)):
                continue
            rows.append({"line": stripped})
        return rows
    active = run_cmd([
        "powershell",
        "-NoProfile",
        "-Command",
        f"Get-CimInstance Win32_Process | Where-Object {{ $_.ProcessId -ne {exclude_pid} -and $_.Name -match 'codex|python' -and $_.CommandLine -match 'autonomous_dev\\.py (run-loop|run-once)|codex .*exec|codex.exe.*exec|codex.cmd.*exec' }} | Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Depth 4"
    ], root, 60)
    return parse_json_array_or_empty(active.get("stdout", ""))


def resource_snapshot(root, config):
    guard = config.get("resourceGuard", {})
    return {
        "guard": guard,
        "freeMemoryMb": available_memory_mb(),
        "freeDiskMb": available_disk_mb(root),
        "activeCodexExec": active_codex_exec_count(root),
        "blocked": resource_block(config, root),
        "cache": runtime_cache_snapshot(root),
    }


def update_health_state(state, root, config):
    resource = resource_snapshot(root, config)
    recommendations = []
    if resource.get("blocked"):
        recommendations.append("Resource guard is blocking work; wait, close heavy apps, or reduce scope.")
    if state.get("drift", {}).get("events"):
        recommendations.append("Policy drift was detected; review the latest run before continuing unattended.")
    if not state.get("queue"):
        recommendations.append("Queue is empty; adopt a goal or add a task before starting unattended execution.")
    state["health"] = {
        "at": utcnow(),
        "host": config.get("host"),
        "coordination": config.get("coordination"),
        "toolPolicy": config.get("toolPolicy"),
        "nativeIntegration": config.get("nativeIntegration"),
        "resource": resource,
        "controllerLock": str(controller_lock_file(root)),
        "recommendations": recommendations,
    }


def build_permission_audit(root):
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
    if resource_block(config, root):
        recommendations.append("Resource guard is currently blocking work; wait, close heavy apps, or raise thresholds only if the device has safe headroom.")
    return {
        "project": str(root),
        "projectCommand": config.get("codexCommand"),
        "projectAutonomy": config.get("autonomy"),
        "host": config.get("host"),
        "coordination": config.get("coordination"),
        "toolPolicy": config.get("toolPolicy"),
        "nativeIntegration": config.get("nativeIntegration"),
        "codexNativeCapabilities": detect_codex_native_capabilities(root),
        "controllerLock": str(controller_lock_file(root)),
        "projectVerificationPolicy": config.get("verificationPolicy"),
        "retention": config.get("retention"),
        "resource": resource_snapshot(root, config),
        "ordinaryCodexSandbox": sandbox,
        "queueSize": len(state.get("queue", [])),
        "activeExecProcesses": active_exec_processes(root),
        "parentSessionLimit": "NightPilot can harden child Codex processes and future Codex defaults, but it cannot rewrite an already-running parent Codex session's approval policy.",
        "recommendations": recommendations,
    }


def audit_permissions(args):
    root = resolve_target_path(args.path)
    print(json.dumps(build_permission_audit(root), ensure_ascii=False, indent=2))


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
    safety = config.get("safety", {})
    host = config.get("host", {})
    coordination = config.get("coordination", {})
    tool_policy = config.get("toolPolicy", {})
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
    forbidden_recovery = safety.get("forbiddenRecoveryActions") or []
    return "\n".join([
        "You are an autonomous Codex implementation worker.",
        "You are operating inside a NightPilot-managed Codex workflow. NightPilot augments Codex; it is not a standalone agent runtime.",
        f"Host mode: {host.get('mode', 'codex-coupled')}. State owner: {coordination.get('stateOwner', 'single-controller')}.",
        "",
        "Operate on one task only. Keep changes small, reviewable, and verified.",
        "Do not start parallel implementation workers or mutate the same NightPilot state from another process.",
        "Parallel handoffs are for isolated scouting/review unless the single controller owner imports the result.",
        "Use sub-agents only for bounded scouting, review, verification, or release hygiene; do not use them as parallel implementation owners.",
        "Prefer Codex-native mechanisms when available: codex exec/resume for workers, codex review for review, Codex thread/fork/handoff tools for thread work, Codex sandbox for sandboxed commands, and MCP/plugin mechanisms for external tools.",
        "Do not reimplement Codex threads, reviews, sandboxing, MCP auth, or plugin discovery inside project code.",
        "Use browser/computer/device-control tools for non-destructive inspection, diagnostics, and local verification when they unblock the task.",
        "Do not use device control for account authorization, payment, credential entry, OS network rewrites, publishing, broad deletes, or destructive resets.",
        "Do not stage, commit, push, reset, or delete unrelated files unless explicitly requested.",
        "If auth is missing, stop only the auth-dependent part and report the exact requirement.",
        "If the network fails, preserve state, classify it as retryable when safe, use bounded backoff, and continue independent local work.",
        "Never respond to network failure by changing OS/network settings, restarting/reinstalling Codex, reopening the parent Codex app, or creating/reimplementing Codex.",
        "",
        "Autonomy policy:",
        "\n".join(f"- {rule}" for rule in autonomy_rules),
        "",
        "Forbidden recovery actions:",
        "\n".join(f"- {rule}" for rule in forbidden_recovery) if forbidden_recovery else "- none",
        "",
        "Tool policy:",
        json.dumps(tool_policy, ensure_ascii=False, indent=2),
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
    jitter = random.randint(0, max(1, min(30, delay // 10)))
    delay = min(cap, delay + jitter)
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
    codex_seconds = int(config.get("timeouts", {}).get("codexSeconds", 10800))
    max_age = max(14400, codex_seconds + 600)
    lock_path, payload = acquire_controller_lock(root, max_age)
    if not lock_path:
        result = {
            "status": "controller_locked",
            "category": "coordination_conflict",
            "message": "Another NightPilot controller owns this project queue. Do not run parallel implementation loops against the same state.",
            "lock": payload,
        }
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result
    try:
        return run_once_locked(args)
    finally:
        release_controller_lock(lock_path)


def run_once_locked(args):
    root = project_root()
    ensure_initialized(root)
    config = load_config(root)
    state = load_state(root)
    task = select_task(state)
    if not task:
        result = {"status": "idle", "category": "no_ready_task", "queueSize": len(state.get("queue", []))}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result
    pressure = resource_block(config)
    if pressure:
        task["status"] = "retry_wait"
        task["nextRunAt"] = (datetime.now(timezone.utc) + timedelta(seconds=pressure["delaySeconds"])).replace(microsecond=0).isoformat()
        task.setdefault("history", []).append({"at": utcnow(), "status": "retry_wait", "category": "resource_pressure", **pressure})
        save_state(root, state)
        result = {"status": "retry_wait", "taskId": task["id"], **pressure}
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return result
    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{task['id']}"
    run_dir = state_dir(root) / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    task["status"] = "running"
    task["attempts"] = int(task.get("attempts", 0)) + 1
    task["updatedAt"] = utcnow()
    update_health_state(state, root, config)
    save_state(root, state)

    try:
        workdir = prepare_workdir(root, config, task)
        prompt = build_prompt(root, task, workdir, config)
        (run_dir / "prompt.md").write_text(prompt, encoding="utf-8")
        command = list(config.get("codexCommand") or ["codex", "exec", "-"])
        output_file = run_dir / "last-message.md"
        if command and (is_codex_command_token(command[0]) or find_codex_command_index(command) >= 0):
            if "-o" not in command and "--output-last-message" not in command:
                try:
                    exec_index = command.index("exec")
                    command[exec_index + 1:exec_index + 1] = ["-o", str(output_file)]
                except ValueError:
                    command.extend(["-o", str(output_file)])
        cache_dir = state_dir(root) / "npm-cache"
        codex_result = run_cmd(command, workdir, int(config["timeouts"]["codexSeconds"]), stdin=prompt, log_path=run_dir / "codex.log", npm_cache_dir=cache_dir)
        category = "ok" if codex_result["ok"] else classify(codex_result)
        drift_findings = detect_policy_drift(codex_result)
        if drift_findings:
            category = "policy_drift"
        verify_results = []
        verification_commands = task.get("verification") or config.get("verification") or []
        if codex_result["ok"]:
            for item in verification_commands:
                cmd = item if isinstance(item, list) else item.split()
                result = run_cmd(cmd, workdir, int(config["timeouts"]["commandSeconds"]), log_path=run_dir / f"verify-{len(verify_results)+1}.log", npm_cache_dir=cache_dir)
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
        elif category == "network_transient":
            state["networkBlocks"].append({"taskId": task["id"], "runId": run_id, "at": utcnow()})
            if task["attempts"] < int(task.get("maxAttempts") or config["retry"]["maxAttempts"]):
                status = "retry_wait"
                task["nextRunAt"] = retry_time(config, task["attempts"])
            else:
                status = "blocked_network"
        elif category in ("timeout", "command_failed") and task["attempts"] < int(task.get("maxAttempts") or config["retry"]["maxAttempts"]):
            status = "retry_wait"
            task["nextRunAt"] = retry_time(config, task["attempts"])
        elif category == "worktree_conflict":
            status = "blocked_worktree"
        elif category == "policy_drift":
            status = "failed"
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
            "policyDrift": drift_findings,
            "lastMessage": str(output_file) if output_file.exists() else "",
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
    if category == "policy_drift":
        state.setdefault("drift", {}).setdefault("events", []).append({
            "taskId": task["id"],
            "runId": run_id,
            "at": utcnow(),
            "findings": record.get("policyDrift", []),
        })
    update_health_state(state, root, config)
    state["runs"].append(record)
    write_json(run_dir / "run.json", record)
    save_state(root, state)
    print(json.dumps(record, ensure_ascii=True, indent=2))
    return record


def status_cmd(args):
    root = project_root()
    ensure_initialized(root)
    config = load_config(root)
    state = load_state(root)
    summary = {
        "state": str(state_file(root)),
        "updatedAt": state.get("updatedAt"),
        "host": config.get("host"),
        "coordination": config.get("coordination"),
        "toolPolicy": config.get("toolPolicy"),
        "nativeIntegration": config.get("nativeIntegration"),
        "codexNativeCapabilities": detect_codex_native_capabilities(root),
        "controllerLock": str(controller_lock_file(root)),
        "health": state.get("health", {}),
        "drift": state.get("drift", {}),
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


def trim_tail(items, limit):
    if not isinstance(items, list) or limit is None or int(limit) < 0:
        return items, 0
    limit = int(limit)
    if len(items) <= limit:
        return items, 0
    return items[-limit:], len(items) - limit


def prune_files_by_age_and_size(directory, max_bytes, max_age_days, dry_run=False):
    directory = Path(directory)
    removed = []
    removed_bytes = 0
    if not directory.exists():
        return removed, removed_bytes
    files = [item for item in directory.rglob("*") if item.is_file()]
    total = 0
    rows = []
    cutoff = time.time() - (int(max_age_days) * 86400) if int(max_age_days) >= 0 else None
    for file in files:
        try:
            stat = file.stat()
        except OSError:
            continue
        total += stat.st_size
        rows.append((file, stat.st_size, stat.st_mtime))
    rows.sort(key=lambda item: item[2])
    for file, size, mtime in rows:
        too_old = cutoff is not None and mtime < cutoff
        too_large = max_bytes >= 0 and total > max_bytes
        if not (too_old or too_large):
            continue
        removed.append(str(file))
        removed_bytes += size
        total -= size
        if not dry_run:
            try:
                file.unlink()
            except OSError:
                pass
    if not dry_run:
        for directory_path in sorted([item for item in directory.rglob("*") if item.is_dir()], key=lambda item: len(item.parts), reverse=True):
            try:
                directory_path.rmdir()
            except OSError:
                pass
    return removed, removed_bytes


def cleanup_artifacts(root, config, dry_run=False):
    base = state_dir(root).resolve()
    runs = base / "runs"
    retention = config.get("retention", {})
    max_runs = int(retention.get("maxRuns", 80))
    max_state_runs = int(retention.get("maxStateRuns", 200))
    max_blocks = int(retention.get("maxBlocks", 100))
    max_handoffs = int(retention.get("maxHandoffs", 40))
    max_task_history = int(retention.get("maxTaskHistory", 50))
    max_age_days = int(retention.get("maxRunAgeDays", 14))
    max_log_bytes = int(retention.get("maxLogBytes", DEFAULT_MAX_LOG_BYTES))
    max_cache_bytes = int(retention.get("maxCacheBytes", 200 * 1024 * 1024))
    removed = []
    truncated = []
    state_trim = {}
    if runs.exists():
        run_dirs = [item for item in runs.iterdir() if item.is_dir()]
        run_dirs.sort(key=lambda item: item.stat().st_mtime, reverse=True)
        cutoff = time.time() - (max_age_days * 86400)
        for index, run_dir in enumerate(run_dirs):
            too_many = max_runs >= 0 and index >= max_runs
            too_old = max_age_days >= 0 and run_dir.stat().st_mtime < cutoff
            if not (too_many or too_old):
                continue
            resolved = run_dir.resolve()
            if base not in resolved.parents:
                continue
            removed.append(str(run_dir))
            if not dry_run:
                shutil.rmtree(run_dir, ignore_errors=True)
    for log in base.rglob("*.log") if base.exists() else []:
        try:
            before = log.stat().st_size
        except OSError:
            continue
        if before <= max_log_bytes:
            continue
        truncated.append(str(log))
        if not dry_run:
            truncate_file_tail(log, max_log_bytes)
    if state_file(root).exists():
        state = load_state(root)
        state["runs"], state_trim["runs"] = trim_tail(state.get("runs", []), max_state_runs)
        state["authBlocks"], state_trim["authBlocks"] = trim_tail(state.get("authBlocks", []), max_blocks)
        state["networkBlocks"], state_trim["networkBlocks"] = trim_tail(state.get("networkBlocks", []), max_blocks)
        task_histories = 0
        for task in state.get("queue", []):
            trimmed, removed_count = trim_tail(task.get("history", []), max_task_history)
            task["history"] = trimmed
            task_histories += removed_count
        state_trim["taskHistory"] = task_histories
        if not dry_run and any(state_trim.values()):
            save_state(root, state)
    removed_handoffs, removed_handoff_bytes = prune_files_by_age_and_size(base / "handoffs", -1 if max_handoffs < 0 else max_handoffs * DEFAULT_MAX_LOG_BYTES, max_age_days, dry_run)
    handoff_dir = base / "handoffs"
    if handoff_dir.exists() and max_handoffs >= 0:
        handoffs = [item for item in handoff_dir.glob("*.md") if item.is_file()]
        handoffs.sort(key=lambda item: item.stat().st_mtime, reverse=True)
        for handoff in handoffs[max_handoffs:]:
            removed_handoffs.append(str(handoff))
            if not dry_run:
                try:
                    handoff.unlink()
                except OSError:
                    pass
    removed_cache_files, removed_cache_bytes = prune_files_by_age_and_size(base / "npm-cache", max_cache_bytes, max_age_days, dry_run)
    return {
        "stateDir": str(base),
        "removedRuns": removed,
        "truncatedLogs": truncated,
        "stateTrim": state_trim,
        "removedHandoffs": removed_handoffs,
        "removedHandoffBytes": removed_handoff_bytes,
        "removedCacheFiles": removed_cache_files,
        "removedCacheBytes": removed_cache_bytes,
        "dryRun": dry_run,
    }


def cleanup_cmd(args):
    root = resolve_target_path(args.path)
    ensure_initialized(root)
    result = cleanup_artifacts(root, load_config(root), dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def retrofit_state(args):
    root = resolve_target_path(args.path)
    ensure_initialized(root)
    state = load_state(root)
    updated = retrofit_queue_prompts(state)
    if updated:
        state["conversation"]["turns"].append({
            "id": f"turn-{len(state['conversation']['turns']) + 1}",
            "at": utcnow(),
            "role": "system",
            "text": "Retrofitted NightPilot runtime guard into queued task prompts for old workflow compatibility.",
            "summary": "Retrofitted NightPilot runtime guard into queued task prompts for old workflow compatibility.",
            "tags": ["decision", "next_action"],
            "taskId": "",
        })
        rebuild_conversation_indexes(state["conversation"])
    save_state(root, state)
    print(json.dumps({"project": str(root), "retrofittedTasks": updated, "marker": PROMPT_GUARD_MARKER}, ensure_ascii=False, indent=2))


def is_probably_text(path, sample_size=4096):
    try:
        with open(path, "rb") as handle:
            sample = handle.read(sample_size)
    except OSError:
        return False
    if b"\x00" in sample:
        return False
    return True


def default_privacy_terms():
    windows_home_prefix = "C:" + "\\Users" + "\\"
    windows_home_slash = "C:" + "/Users" + "/"
    terms = [
        windows_home_prefix,
        windows_home_slash,
        str(Path.home()),
        str(Path.home()).replace("\\", "/"),
    ]
    username = os.environ.get("USERNAME") or os.environ.get("USER")
    if username:
        terms.append(username)
    return [term for term in terms if term]


def privacy_scan_path(root, extra_terms=None):
    root = Path(root).expanduser().resolve()
    skip_dirs = {".git", "__pycache__", ".pytest_cache", ".ruff_cache"}
    dependency_dirs = {"node_modules", ".venv", "venv"}
    runtime_dirs = {".codex-autonomous", ".npm-cache", ".playwright-mcp", ".automation-state"}
    terms = default_privacy_terms() + list(extra_terms or [])
    secret_patterns = [
        re.compile(r"(?i)(api[_-]?key|secret|password|access[_-]?token|refresh[_-]?token)\s*[:=]\s*['\"]?[^'\"\s]{8,}"),
        re.compile(r"\b(sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9-]{20,})\b"),
    ]
    issues = []
    if not root.exists():
        return [{"path": str(root), "kind": "missing_path", "match": "path does not exist"}]
    reported_dirs = set()
    for path in root.rglob("*"):
        rel = path.relative_to(root).as_posix()
        parts = set(Path(rel).parts)
        if parts & skip_dirs:
            continue
        dependency_hit = sorted(parts & dependency_dirs)
        if dependency_hit:
            key = dependency_hit[0]
            if key not in reported_dirs:
                issues.append({"path": key, "kind": "dependency_directory", "match": key})
                reported_dirs.add(key)
            continue
        runtime_hit = sorted(parts & runtime_dirs)
        if runtime_hit:
            key = runtime_hit[0]
            if key not in reported_dirs:
                issues.append({"path": key, "kind": "runtime_directory", "match": key})
                reported_dirs.add(key)
            continue
        if path.is_dir():
            continue
        if path.stat().st_size > 2 * 1024 * 1024 or not is_probably_text(path):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for term in terms:
            if term and term in text:
                issues.append({"path": rel, "kind": "private_term", "match": term})
        for pattern in secret_patterns:
            if pattern.search(text):
                issues.append({"path": rel, "kind": "secret_like", "match": pattern.pattern})
    return issues


def privacy_scan(args):
    issues = privacy_scan_path(args.path or project_root(), args.deny or [])
    result = {"path": str(Path(args.path or project_root()).expanduser().resolve()), "ok": not issues, "issues": issues}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.fail and issues:
        raise SystemExit(1)


def release_check(args):
    root = resolve_target_path(args.path)
    script = Path(__file__).resolve()
    selftest = script.with_name("autonomous_dev_selftest.py")
    checks = []
    commands = [
        [sys.executable, str(selftest)],
        [sys.executable, str(script), "doctor"],
        [sys.executable, str(script), "privacy-scan", "--path", str(root), "--fail"],
    ]
    for command in commands:
        result = run_cmd(command, root, int(args.timeout_seconds))
        checks.append({
            "command": render_command(command),
            "ok": result["ok"],
            "code": result["code"],
            "durationSeconds": result["durationSeconds"],
            "category": "ok" if result["ok"] else classify(result),
            "stdoutTail": compact_text(result.get("stdout", ""), 1000),
            "stderrTail": compact_text(result.get("stderr", ""), 1000),
        })
    overall = all(item["ok"] for item in checks)
    payload = {"ok": overall, "project": str(root), "checks": checks}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if args.fail and not overall:
        raise SystemExit(1)


def sleep_ready_report(root):
    config = load_config(root)
    state = load_state(root)
    audit = build_permission_audit(root)
    ready_tasks = [task for task in state.get("queue", []) if task.get("status") in ("ready", "retry_wait")]
    blocked_tasks = [task for task in state.get("queue", []) if str(task.get("status", "")).startswith("blocked")]
    ready = bool(ready_tasks) and not audit["resource"].get("blocked")
    return {
        "readyForUnattendedRun": ready,
        "goalState": str(state_file(root)),
        "host": config.get("host"),
        "coordination": config.get("coordination"),
        "toolPolicy": config.get("toolPolicy"),
        "controllerLock": str(controller_lock_file(root)),
        "queueSize": len(state.get("queue", [])),
        "readyTasks": len(ready_tasks),
        "blockedTasks": len(blocked_tasks),
        "authBlocks": len(state.get("authBlocks", [])),
        "networkBlocks": len(state.get("networkBlocks", [])),
        "driftEvents": len(state.get("drift", {}).get("events", [])),
        "resource": audit["resource"],
        "recommendations": audit.get("recommendations", []),
        "parentSessionLimit": audit.get("parentSessionLimit"),
    }


def sleep_ready(args):
    root = resolve_target_path(args.path)
    ensure_initialized(root)
    print(json.dumps(sleep_ready_report(root), ensure_ascii=False, indent=2))


def activate(args):
    root = resolve_target_path(args.path)
    root.mkdir(parents=True, exist_ok=True)
    ensure_initialized(root)
    steps = [{"step": "init", "stateDir": str(state_dir(root))}]
    if args.harden_global and not args.skip_global:
        steps.append({"step": "harden-global", **harden_global_config_file(args.config_path or None)})
    config = load_config(root)
    if args.autonomy_level:
        config.setdefault("autonomy", {})["level"] = args.autonomy_level
    if args.min_free_memory_mb is not None:
        config.setdefault("resourceGuard", {})["minFreeMemoryMb"] = int(args.min_free_memory_mb)
    save_config(root, config)
    steps.append({"step": "harden-project", "config": str(config_file(root)), "autonomy": load_config(root).get("autonomy")})
    state = load_state(root)
    goal = args.goal.strip() or "Continue the current project safely with NightPilot autonomous development."
    seeded = 0
    if args.force_seed or not state.get("queue"):
        for task in goal_tasks(goal, args.max_attempts):
            if any(existing["id"] == task["id"] for existing in state["queue"]):
                continue
            add_task_to_state(state, task)
            seeded += 1
    retrofitted = retrofit_queue_prompts(state)
    state["conversation"]["turns"].append({
        "id": f"turn-{len(state['conversation']['turns']) + 1}",
        "at": utcnow(),
        "role": "system",
        "text": f"NightPilot activated. Goal: {goal}",
        "summary": compact_text(f"NightPilot activated. Goal: {goal}", 300),
        "tags": ["decision", "next_action"],
        "taskId": "",
    })
    rebuild_conversation_indexes(state["conversation"])
    save_state(root, state)
    steps.append({"step": "adopt-workflow", "goal": goal, "seededTasks": seeded, "retrofittedTasks": retrofitted, "queueSize": len(state["queue"])})
    cleanup_result = cleanup_artifacts(root, load_config(root), dry_run=args.cleanup_dry_run)
    steps.append({"step": "cleanup", **cleanup_result})
    report = sleep_ready_report(root)
    result = {
        "project": str(root),
        "steps": steps,
        "sleepReady": report,
        "startLoop": bool(args.start_loop),
        "nextCommand": render_command(controller_command("run-loop", "--max-cycles", "0")),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.start_loop:
        loop_args = argparse.Namespace(max_cycles=args.max_cycles, idle_seconds=args.idle_seconds)
        old_cwd = Path.cwd()
        try:
            os.chdir(root)
            run_loop(loop_args)
        finally:
            os.chdir(old_cwd)


def resolve_skill_dir_from_script():
    script = Path(__file__).resolve()
    candidates = [
        script.parent.parent / "skills" / "codex-autonomous-dev",
        script.parent.parent,
    ]
    for candidate in candidates:
        if (candidate / "SKILL.md").exists():
            return candidate
    return candidates[0]


def doctor(args):
    root = project_root()
    config = load_config(root)
    checks = []
    for cmd in (["git", "--version"], ["codex", "doctor"]):
        if shutil.which(cmd[0]) is None:
            checks.append({"command": cmd, "ok": False, "category": "missing_command"})
            continue
        result = run_cmd(cmd, root, 120)
        checks.append({"command": cmd, "ok": result["ok"], "code": result["code"], "category": "ok" if result["ok"] else classify(result)})
    skill_root = resolve_skill_dir_from_script()
    skill_file = skill_root / "SKILL.md"
    lock_file = skill_root / "NIGHTPILOT_REQUIREMENTS_LOCK.md"
    skill_text = skill_file.read_text(encoding="utf-8", errors="replace") if skill_file.exists() else ""
    trigger_terms = ("夜航员", "全自动", "无人开发", "activate")
    trigger_ok = all(term in skill_text for term in trigger_terms)
    checks.append({
        "name": "skill-readable-triggers",
        "ok": trigger_ok,
        "category": "ok" if trigger_ok else "skill_trigger_gap",
    })
    checks.append({
        "name": "requirements-lock",
        "ok": lock_file.exists(),
        "category": "ok" if lock_file.exists() else "missing_requirements_lock",
    })
    checks.append({
        "name": "resource-guard",
        "ok": not bool(resource_block(config, root)),
        "category": "ok" if not bool(resource_block(config, root)) else "resource_pressure",
        "snapshot": resource_snapshot(root, config),
    })
    native = detect_codex_native_capabilities(root)
    required_native = ("exec", "review", "sandbox", "doctorJson")
    native_ok = native.get("available") and all(native.get("capabilities", {}).get(item) for item in required_native)
    checks.append({
        "name": "codex-native-capabilities",
        "ok": bool(native_ok),
        "category": "ok" if native_ok else "native_capability_gap",
        "snapshot": native,
    })
    checks.append({
        "name": "controller-python",
        "ok": bool(sys.executable),
        "category": "ok" if sys.executable else "python_resolution_gap",
        "command": render_command(controller_command("status")),
    })
    privacy_issues = privacy_scan_path(skill_root)
    checks.append({
        "name": "skill-privacy-scan",
        "ok": not privacy_issues,
        "category": "ok" if not privacy_issues else "privacy_issue",
        "issues": privacy_issues[:20],
    })
    print(json.dumps({"project": str(root), "skillRoot": str(skill_root), "checks": checks}, ensure_ascii=False, indent=2))


def init_cmd(args):
    root = project_root()
    ensure_initialized(root)
    print(f"initialized {state_dir(root)}")


def run_loop(args):
    cycles = 0
    while args.max_cycles == 0 or cycles < args.max_cycles:
        result = run_once(args) or {}
        root = project_root()
        cleanup_artifacts(root, load_config(root))
        cycles += 1
        delay = args.idle_seconds
        if result.get("status") == "idle":
            delay = max(delay, int(getattr(args, "empty_queue_seconds", 300)))
        elif result.get("status") == "controller_locked":
            delay = max(delay, int(getattr(args, "lock_wait_seconds", 120)))
        time.sleep(delay)


def main(argv=None):
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init").set_defaults(func=init_cmd)
    sub.add_parser("status").set_defaults(func=status_cmd)
    sub.add_parser("doctor").set_defaults(func=doctor)
    activate_parser = sub.add_parser("activate")
    activate_parser.add_argument("--path", default="")
    activate_parser.add_argument("--goal", default="")
    activate_parser.add_argument("--max-attempts", type=int, default=3)
    activate_parser.add_argument("--autonomy-level", choices=["conservative", "balanced", "aggressive"], default="aggressive")
    activate_parser.add_argument("--min-free-memory-mb", type=int, default=None)
    activate_parser.add_argument("--harden-global", action="store_true")
    activate_parser.add_argument("--skip-global", action="store_true")
    activate_parser.add_argument("--config-path", default="")
    activate_parser.add_argument("--force-seed", action="store_true")
    activate_parser.add_argument("--cleanup-dry-run", action="store_true")
    activate_parser.add_argument("--start-loop", action="store_true")
    activate_parser.add_argument("--max-cycles", type=int, default=0)
    activate_parser.add_argument("--idle-seconds", type=int, default=60)
    activate_parser.set_defaults(func=activate)
    sleep = sub.add_parser("sleep-ready")
    sleep.add_argument("--path", default="")
    sleep.set_defaults(func=sleep_ready)
    cleanup = sub.add_parser("cleanup")
    cleanup.add_argument("--path", default="")
    cleanup.add_argument("--dry-run", action="store_true")
    cleanup.set_defaults(func=cleanup_cmd)
    retrofit = sub.add_parser("retrofit-state")
    retrofit.add_argument("--path", default="")
    retrofit.set_defaults(func=retrofit_state)
    privacy = sub.add_parser("privacy-scan")
    privacy.add_argument("--path", default="")
    privacy.add_argument("--deny", action="append", default=[])
    privacy.add_argument("--fail", action="store_true")
    privacy.set_defaults(func=privacy_scan)
    release = sub.add_parser("release-check")
    release.add_argument("--path", default="")
    release.add_argument("--timeout-seconds", type=int, default=120)
    release.add_argument("--fail", action="store_true")
    release.set_defaults(func=release_check)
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
    loop.add_argument("--empty-queue-seconds", type=int, default=300)
    loop.add_argument("--lock-wait-seconds", type=int, default=120)
    loop.set_defaults(func=run_loop)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
