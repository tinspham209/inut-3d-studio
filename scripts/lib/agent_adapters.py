"""Agent-agnostic AI coding agent adapter layer for INUT 3D Studio (Python stdlib only).

Supports any local AI coding agent without forcing a single CLI:
- `auto`: Auto-detect first available local CLI (`INUT_AGENT_ORDER`, default: codex,claude,opencode,agy,gemini)
- `codex`: Codex CLI (`codex exec --sandbox workspace-write -i ... -`)
- `claude`: Claude Code CLI (`claude -p --permission-mode acceptEdits`)
- `opencode`: OpenCode CLI (`opencode run -f ...`)
- `agy`: Antigravity CLI (`agy -p --mode accept-edits`)
- `gemini`: Gemini CLI (`gemini -p ...`)
- `custom`: Any CLI/wrapper via `--agent-cmd` or `INUT_AGENT_CMD`
- `none`: Interactive / IDE agent handoff (Cursor, Windsurf, Copilot, etc.) — no CLI subprocess required

Preserves each tool's existing user model, provider, and authentication configuration.
Never enables permission-bypass or sandbox-bypass flags by default.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


SUPPORTED_AGENTS = ("auto", "codex", "claude", "opencode", "agy", "gemini", "custom", "none")
DEFAULT_AGENT_ORDER = ("codex", "claude", "opencode", "agy", "gemini")

_ENV_BIN_MAP = {
    "codex": "INUT_CODEX_BIN",
    "claude": "INUT_CLAUDE_BIN",
    "opencode": "INUT_OPENCODE_BIN",
    "agy": "INUT_AGY_BIN",
    "gemini": "INUT_GEMINI_BIN",
}

_EXTRA_CANDIDATES = {
    "codex": ("/opt/homebrew/bin/codex", "/usr/local/bin/codex"),
    "claude": ("/opt/homebrew/bin/claude", "/usr/local/bin/claude", str(Path.home() / ".local/bin/claude")),
    "opencode": ("/opt/homebrew/bin/opencode", "/usr/local/bin/opencode", str(Path.home() / ".local/bin/opencode")),
    "agy": (str(Path.home() / ".local/bin/agy"), "/opt/homebrew/bin/agy", "/usr/local/bin/agy"),
    "gemini": ("/opt/homebrew/bin/gemini", "/usr/local/bin/gemini", str(Path.home() / ".local/bin/gemini")),
}


@dataclass(frozen=True)
class AgentInfo:
    name: str
    executable: Optional[str]
    installed: bool
    native_image_flag: bool
    mode: str  # "cli", "custom", "none"


@dataclass(frozen=True)
class AgentRunResult:
    agent: str
    returncode: int
    message: str
    stderr: str
    auth_issue: bool
    command: List[str]


def discover_agent_binary(agent_name: str) -> Optional[str]:
    """Locate an agent CLI executable without mutating PATH or user config."""
    if agent_name not in _ENV_BIN_MAP:
        return None
    candidates: List[str] = []
    env_override = os.environ.get(_ENV_BIN_MAP[agent_name])
    if env_override:
        candidates.append(env_override)
    which_bin = shutil.which(agent_name)
    if which_bin:
        candidates.append(which_bin)
    candidates.extend(_EXTRA_CANDIDATES.get(agent_name, ()))
    seen = set()
    for cand in candidates:
        if not cand or cand in seen:
            continue
        seen.add(cand)
        p = Path(cand).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def detect_all_agents() -> List[AgentInfo]:
    """Return discovery info for all built-in CLI agent adapters."""
    out: List[AgentInfo] = []
    for name in DEFAULT_AGENT_ORDER:
        exe = discover_agent_binary(name)
        out.append(
            AgentInfo(
                name=name,
                executable=exe,
                installed=exe is not None,
                native_image_flag=name in ("codex", "opencode"),
                mode="cli",
            )
        )
    return out


def resolve_agent(
    requested: str = "auto",
    *,
    custom_cmd: Optional[str] = None,
) -> AgentInfo:
    """Resolve requested agent name ('auto', built-in, 'custom', or 'none')."""
    req = (requested or "auto").strip().lower()
    if req not in SUPPORTED_AGENTS:
        raise ValueError(f"Unsupported agent {req!r}. Supported: {', '.join(SUPPORTED_AGENTS)}")

    if req == "none":
        return AgentInfo(name="none", executable=None, installed=True, native_image_flag=False, mode="none")

    if req == "custom":
        tpl = custom_cmd or os.environ.get("INUT_AGENT_CMD")
        if not tpl:
            return AgentInfo(name="custom", executable=None, installed=False, native_image_flag=False, mode="custom")
        parts = shlex.split(tpl)
        exe = parts[0] if parts else None
        return AgentInfo(name="custom", executable=exe, installed=bool(exe), native_image_flag=False, mode="custom")

    if req == "auto":
        if custom_cmd or os.environ.get("INUT_AGENT_CMD"):
            return resolve_agent("custom", custom_cmd=custom_cmd)
        order_env = os.environ.get("INUT_AGENT_ORDER", "")
        order = [x.strip().lower() for x in order_env.split(",") if x.strip()] if order_env else list(DEFAULT_AGENT_ORDER)
        for cand in order:
            if cand not in DEFAULT_AGENT_ORDER:
                continue
            exe = discover_agent_binary(cand)
            if exe:
                return AgentInfo(
                    name=cand,
                    executable=exe,
                    installed=True,
                    native_image_flag=cand in ("codex", "opencode"),
                    mode="cli",
                )
        return AgentInfo(name="none", executable=None, installed=True, native_image_flag=False, mode="none")

    exe = discover_agent_binary(req)
    return AgentInfo(
        name=req,
        executable=exe,
        installed=exe is not None,
        native_image_flag=req in ("codex", "opencode"),
        mode="cli",
    )


def _detect_auth_issue(stderr: str, stdout: str = "") -> bool:
    combined = (stderr + "\n" + stdout).lower()
    markers = (
        "not logged in",
        "codex_api_key",
        "anthropic_api_key",
        "gemini_api_key",
        "openai_api_key",
        "unauthorized",
        "authentication required",
        "please log in",
        "run `codex login`",
        "run `claude login`",
        "run `agy login`",
        "no credentials",
    )
    return any(m in combined for m in markers)


def build_agent_command(
    agent: AgentInfo,
    *,
    prompt: str,
    prompt_file: Path,
    project_root: Path,
    job_dir: Path,
    images: Sequence[Path],
    output_last_msg: Path,
    model: Optional[str] = None,
    read_only: bool = False,
    custom_cmd: Optional[str] = None,
) -> Tuple[List[str], Optional[str], Dict[str, str]]:
    """Build (argv, stdin_text, extra_env) for the selected agent using verified CLI flags only."""
    raster_imgs = [str(p) for p in images if p.suffix.lower() in (".png", ".jpg", ".jpeg")]
    all_imgs = [str(p) for p in images]
    extra_env: Dict[str, str] = {}

    if agent.name == "codex":
        assert agent.executable
        cmd = [agent.executable, "exec", "--sandbox", "read-only" if read_only else "workspace-write"]
        if read_only:
            cmd.append("--ephemeral")
        cmd.extend(["-C", str(project_root)])
        if model:
            cmd.extend(["-m", model])
        if not read_only:
            cmd.extend(["-o", str(output_last_msg)])
        for img in raster_imgs:
            cmd.extend(["-i", img])
        cmd.append("-")
        return cmd, prompt, extra_env

    if agent.name == "claude":
        assert agent.executable
        cmd = [
            agent.executable,
            "-p",
            "--permission-mode",
            "plan" if read_only else "acceptEdits",
        ]
        if read_only:
            cmd.append("--no-session-persistence")
        if model:
            cmd.extend(["--model", model])
        return cmd, prompt, extra_env

    if agent.name == "opencode":
        assert agent.executable
        cmd = [agent.executable, "run", "--dir", str(project_root)]
        if model:
            cmd.extend(["-m", model])
        for img in all_imgs:
            cmd.extend(["-f", img])
        cmd.append(prompt)
        return cmd, None, extra_env

    if agent.name == "agy":
        assert agent.executable
        cmd = [agent.executable, "-p", "--mode", "plan" if read_only else "accept-edits"]
        if read_only:
            cmd.append("--sandbox")
        if model:
            cmd.extend(["--model", model])
        cmd.append(prompt)
        return cmd, None, extra_env

    if agent.name == "gemini":
        assert agent.executable
        cmd = [agent.executable, "-p", prompt]
        if model:
            cmd.extend(["-m", model])
        return cmd, None, extra_env

    if agent.name == "custom":
        tpl = custom_cmd or os.environ.get("INUT_AGENT_CMD")
        if not tpl:
            raise ValueError("Custom agent selected, but neither --agent-cmd nor INUT_AGENT_CMD was set.")
        mapping = {
            "prompt_file": str(prompt_file),
            "job_dir": str(job_dir),
            "project_root": str(project_root),
            "output_file": str(output_last_msg),
            "model": model or "",
            "images": ",".join(all_imgs),
        }
        raw_parts = shlex.split(tpl)
        cmd = [part.format(**mapping) for part in raw_parts]
        extra_env = {
            "INUT_PROMPT_FILE": str(prompt_file),
            "INUT_JOB_DIR": str(job_dir),
            "INUT_PROJECT_ROOT": str(project_root),
            "INUT_OUTPUT_FILE": str(output_last_msg),
            "INUT_MODEL": model or "",
            "INUT_IMAGES": "\n".join(all_imgs),
        }
        return cmd, prompt, extra_env

    raise ValueError(f"Agent '{agent.name}' does not execute a CLI subprocess.")


def run_agent(
    agent: AgentInfo,
    *,
    prompt: str,
    prompt_file: Path,
    project_root: Path,
    job_dir: Path,
    images: Sequence[Path],
    output_last_msg: Path,
    log_path: Path,
    model: Optional[str] = None,
    read_only: bool = False,
    custom_cmd: Optional[str] = None,
    timeout: int = 240,
) -> AgentRunResult:
    """Persist prompt_file and execute the configured AI coding agent."""
    prompt_file.parent.mkdir(parents=True, exist_ok=True)
    prompt_file.write_text(prompt, encoding="utf-8")

    if agent.mode == "none" or not agent.installed:
        return AgentRunResult(
            agent=agent.name,
            returncode=127,
            message="",
            stderr=f"Agent '{agent.name}' is not configured for headless CLI execution.",
            auth_issue=False,
            command=[],
        )

    cmd, stdin_text, extra_env = build_agent_command(
        agent,
        prompt=prompt,
        prompt_file=prompt_file,
        project_root=project_root,
        job_dir=job_dir,
        images=images,
        output_last_msg=output_last_msg,
        model=model,
        read_only=read_only,
        custom_cmd=custom_cmd,
    )

    env = os.environ.copy()
    env.update(extra_env)

    proc = subprocess.run(
        cmd,
        cwd=str(project_root),
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )

    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8") as fh:
        fh.write(f"agent={agent.name}\n")
        fh.write(f"$ {' '.join(shlex.quote(c) for c in cmd)}\n")
        fh.write(f"exit_code={proc.returncode}\n")
        fh.write("\n--- STDOUT ---\n")
        fh.write(proc.stdout or "")
        fh.write("\n--- STDERR ---\n")
        fh.write(proc.stderr or "")

    if output_last_msg.is_file() and output_last_msg.stat().st_size > 0:
        msg = output_last_msg.read_text(encoding="utf-8", errors="replace").strip()
    else:
        msg = (proc.stdout or "").strip()
        if msg:
            output_last_msg.parent.mkdir(parents=True, exist_ok=True)
            output_last_msg.write_text(msg + "\n", encoding="utf-8")

    return AgentRunResult(
        agent=agent.name,
        returncode=proc.returncode,
        message=msg,
        stderr=(proc.stderr or "").strip(),
        auth_issue=_detect_auth_issue(proc.stderr or "", proc.stdout or ""),
        command=cmd,
    )


def get_agent_version(agent: AgentInfo) -> str:
    if not agent.executable:
        return ""
    try:
        r = subprocess.run([agent.executable, "--version"], capture_output=True, text=True, timeout=15)
        out = (r.stdout or r.stderr or "").strip()
        return out.splitlines()[0] if out else ""
    except Exception as exc:
        return f"error: {exc}"
