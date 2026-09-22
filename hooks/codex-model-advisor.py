#!/usr/bin/env python3
"""Codex UserPromptSubmit hook for cost-aware model recommendations."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG = SCRIPT_DIR.parent / "codex-config.json"
RUNTIME_DIR = Path(
    os.environ.get(
        "CODEX_MODEL_ROUTER_DIR",
        Path.home() / ".local" / "state" / "codex-model-router",
    )
)
SETTINGS_PATH = RUNTIME_DIR / "settings.json"
STATE_PATH = RUNTIME_DIR / "session-state.json"
LOG_PATH = RUNTIME_DIR / "routing.ndjson"

MODEL_RANK = {
    "gpt-5.4-mini": 1,
    "gpt-5.6-luna": 2,
    "gpt-5.4": 3,
    "gpt-5.5": 3,
    "gpt-5.6-terra": 3,
    "gpt-5.6-sol": 4,
    "gpt-6-astra": 5,
}

FRONTIER_PATTERNS = (
    r"\bcritical production\b|\bactive incident\b|\bdata loss\b",
    r"\bhigh[- ]stakes\b|\bcritical decision\b|\birreversible\b",
    r"\b(?:terra|balanced model) (?:has )?failed twice\b",
    r"\buse (?:the )?(?:strongest|frontier) model\b",
)

COMPLEX_PATTERNS = (
    r"\barchitect(?:ure|ural)?\b",
    r"\bsecurity\b|\bauth(?:entication|orization)?\b|\boauth\b|\bsecrets?\b",
    r"\bmigration\b|\bproduction incident\b|\bhigh[- ]risk\b",
    r"\broot cause\b|\bintermittent\b|\brace condition\b|\bmemory leak\b",
    r"\bregression\b|\bperformance\b|\boptimi[sz]e\b|\bvulnerabilit(?:y|ies)\b",
    r"\bcross[- ]platform\b|\bmulti[- ]system\b|\btrade[- ]?offs?\b",
    r"\bdevelop (?:a )?plan\b|\bdesign (?:a )?plan\b|\bresearch\b",
    r"\bwhy (?:does|is|are)\b|\bdiagnose\b",
)

BALANCED_PATTERNS = (
    r"\bimplement\b|\bbuild\b|\bcreate\b|\badd (?:a )?feature\b",
    r"\bfix\b|\bdebug\b|\brefactor\b|\breview\b",
    r"\bwrite\b|\bupdate\b|\btest\b|\bdeploy\b",
    r"\bcomponent\b|\bservice\b|\bapi\b|\bfunction\b",
)

HANDOFF_PATTERNS = (
    r"\bimplement (?:the |this )?(?:approved )?plan\b",
    r"\bexecute (?:the |this )?(?:approved )?plan\b",
    r"\bfollow (?:the |this )?handoff\b",
    r"\bcarry out (?:the |this )?plan\b",
    r"^\s*(?:ok(?:ay)?[,.]?\s*)?(?:let'?s|lets) do it[.!]?\s*$",
)

FAST_PATTERNS = (
    r"\b(?:single|one)[- ]file\b.*\b(?:change|edit|fix|update|implement)\b",
    r"\b(?:narrow|mechanical)\b.*\b(?:change|edit|fix|update)\b",
    r"\b(?:change|edit|fix|update)\b.*\b(?:single|one)[- ]file\b",
)

SIMPLE_PATTERNS = (
    r"^\s*git\s+(?:status|diff|log|add|commit|push|pull)\b",
    r"\brename (?:the )?(?:file|variable|symbol)\b",
    r"\bformat (?:the )?(?:file|code)\b",
    r"\brun (?:the )?(?:formatter|linter|tests?)\b",
    r"\bremove unused\b|\bsort (?:the )?imports\b",
)


def read_json(path: Path, fallback: Any) -> Any:
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError, TypeError):
        return fallback


def ensure_runtime_dir() -> None:
    RUNTIME_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        RUNTIME_DIR.chmod(0o700)
    except OSError:
        pass


def write_json_atomic(path: Path, payload: Any) -> None:
    ensure_runtime_dir()
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, separators=(",", ":"))
            handle.write("\n")
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except OSError:
            pass


def matches_any(patterns: tuple[str, ...], prompt: str) -> bool:
    return any(re.search(pattern, prompt, flags=re.IGNORECASE) for pattern in patterns)


def is_override_prompt(prompt: str, prefix: str) -> bool:
    """Return true when the prompt starts with the explicit override token."""
    if not prefix:
        return False
    stripped = prompt.lstrip()
    normalized_prefix = prefix.casefold()
    normalized_prompt = stripped.casefold()
    return normalized_prompt == normalized_prefix or normalized_prompt.startswith(
        f"{normalized_prefix} "
    )


def classify(prompt: str) -> tuple[str | None, float, str]:
    word_count = len(prompt.split())
    if matches_any(FRONTIER_PATTERNS, prompt):
        return "frontier", 0.96, "critical escalation requiring frontier reasoning"
    if matches_any(COMPLEX_PATTERNS, prompt):
        return "complex", 0.92, "complex or high-risk reasoning"
    if matches_any(HANDOFF_PATTERNS, prompt):
        return "balanced", 0.94, "approved-plan execution"
    if word_count <= 40 and matches_any(SIMPLE_PATTERNS, prompt):
        return "simple", 0.96, "simple mechanical task"
    if word_count <= 40 and matches_any(FAST_PATTERNS, prompt):
        return "fast", 0.9, "narrow explicitly scoped change"
    if matches_any(BALANCED_PATTERNS, prompt):
        return "balanced", 0.82, "everyday implementation work"
    return None, 0.0, "uncertain task shape"


def load_config() -> dict[str, Any]:
    config_path = Path(os.environ.get("CODEX_MODEL_ROUTING_CONFIG", DEFAULT_CONFIG))
    config = read_json(config_path, {})
    settings = read_json(SETTINGS_PATH, {})
    if isinstance(settings, dict) and settings.get("mode") in {"off", "recommend"}:
        config["mode"] = settings["mode"]
    return config


def load_state() -> dict[str, Any]:
    state = read_json(STATE_PATH, {})
    return state if isinstance(state, dict) else {}


def save_session_state(
    state: dict[str, Any],
    session_id: str,
    role: str,
    model: str,
    prompt_hash: str,
) -> None:
    if not session_id:
        return
    state[session_id] = {
        "role": role,
        "model": model,
        "prompt_hash": prompt_hash,
        "updated_at": int(time.time()),
    }
    cutoff = int(time.time()) - 86400
    compacted = {
        key: value
        for key, value in state.items()
        if isinstance(value, dict) and int(value.get("updated_at", 0)) >= cutoff
    }
    try:
        write_json_atomic(STATE_PATH, compacted)
    except OSError:
        pass


def inherit_short_followup(
    prompt: str,
    session_id: str,
    state: dict[str, Any],
    sticky_seconds: int,
) -> tuple[str | None, float, str]:
    if len(prompt.split()) > 8 or matches_any(HANDOFF_PATTERNS, prompt):
        return None, 0.0, ""
    previous = state.get(session_id, {}) if session_id else {}
    age = int(time.time()) - int(previous.get("updated_at", 0))
    role = previous.get("role")
    if role and age <= sticky_seconds:
        return str(role), 0.9, "short follow-up inherited from this session"
    return None, 0.0, ""


def append_log(entry: dict[str, Any]) -> None:
    try:
        ensure_runtime_dir()
        with LOG_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, separators=(",", ":")) + "\n")
    except OSError:
        pass


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (ValueError, TypeError):
        return 0

    if payload.get("hook_event_name") not in {None, "UserPromptSubmit"}:
        return 0

    prompt = str(payload.get("prompt", ""))
    current_model = str(payload.get("model", "")).lower()
    session_id = str(payload.get("session_id", ""))
    turn_id = str(payload.get("turn_id", ""))
    config = load_config()
    mode = config.get("mode", "recommend")
    override_prefix = str(config.get("override_prefix", "mm:keep"))
    prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]

    if mode == "off":
        return 0

    if is_override_prompt(prompt, override_prefix):
        append_log(
            {
                "event": "override",
                "timestamp": int(time.time()),
                "session_id": session_id,
                "turn_id": turn_id,
                "model": current_model,
                "prompt_hash": prompt_hash,
            }
        )
        return 0

    state = load_state()
    role, confidence, reason = classify(prompt)
    inherited = inherit_short_followup(
        prompt,
        session_id,
        state,
        int(config.get("session_sticky_seconds", 7200)),
    )
    if role is None and inherited[0] is not None:
        role, confidence, reason = inherited

    targets = config.get("targets", {})
    target = targets.get(role, {}) if role else {}
    target_model = str(target.get("model", ""))
    target_reasoning = str(target.get("reasoning", "medium"))

    action = "allow"
    if role and target_model and current_model and target_model != current_model:
        current_rank = MODEL_RANK.get(current_model)
        target_rank = MODEL_RANK.get(target_model)
        if current_rank is not None and target_rank is not None:
            is_step_down = target_rank < current_rank
            minimum = float(config.get("step_down_min_confidence", 0.85))
            if not is_step_down or confidence >= minimum:
                action = "block"

    if role and target_model:
        save_session_state(state, session_id, role, target_model, prompt_hash)

    append_log(
        {
            "event": "recommendation",
            "timestamp": int(time.time()),
            "session_id": session_id,
            "turn_id": turn_id,
            "current_model": current_model,
            "recommended_model": target_model or None,
            "recommended_reasoning": target_reasoning if target_model else None,
            "role": role,
            "confidence": confidence,
            "reason": reason,
            "action": action,
            "word_count": len(prompt.split()),
            "prompt_hash": prompt_hash,
        }
    )

    if action == "block":
        message = (
            f"Model Router recommends {target_model} with {target_reasoning} reasoning "
            f"for this {reason}. Run /model, select {target_model}, then resubmit. "
            f"To keep {current_model}, start the prompt with `{override_prefix} `."
        )
        print(json.dumps({"decision": "block", "reason": message}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
