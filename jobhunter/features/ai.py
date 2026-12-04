# Job Hunter · Copyright (c) 2026 Meet Vishavadia. All rights reserved.
# Source-available for personal use only; see LICENSE. Do not remove this notice.
"""Optional AI. Nothing in Job Hunter needs it: every feature has a non-AI path.

`ai.provider: auto` (default) uses the first one found on this computer:
  1. Antigravity CLI (agy)      Google account login, no API key
  2. Claude Code (claude)       your Claude subscription
  3. Gemini CLI (gemini)        legacy
  4. Gemini API                 GEMINI_API_KEY in .env (free key from aistudio.google.com)
  5. Ollama                     free local AI running on this computer (ollama.com)
Set `ai.provider` to one of: auto, agy, claude, gemini-cli, gemini-api, ollama, none.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.request
from functools import lru_cache
from pathlib import Path

from jobhunter.core import storage
from jobhunter.interface import ui
NAMES = {"agy": "Antigravity", "claude": "Claude Code", "gemini-cli": "Gemini CLI",
         "gemini-api": "Gemini API", "ollama": "Ollama (local)"}
ALIASES = {"antigravity-cli": "agy", "antigravity": "agy", "claude-code": "claude", "gemini": "gemini-cli"}
ORDER = ("agy", "claude", "gemini-cli", "gemini-api", "ollama")
OLLAMA_URL = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")


def env_key(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    env = storage.env_file()
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(f"{name}="):
                return line.split("=", 1)[1].strip().strip('"').strip("'") or None
    return None


def _ollama_models() -> list[str]:
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=1.5) as r:
            return [m["name"] for m in json.load(r).get("models", [])]
    except Exception:
        return []


def available(provider: str) -> bool:
    if provider == "agy":
        return bool(shutil.which("agy") or shutil.which("antigravity"))
    if provider == "claude":
        return bool(shutil.which("claude"))
    if provider == "gemini-cli":
        return bool(shutil.which("gemini"))
    if provider == "gemini-api":
        return bool(env_key("GEMINI_API_KEY"))
    if provider == "ollama":
        return bool(_ollama_models())
    return False


@lru_cache(maxsize=None)
def detect_all() -> tuple[str, ...]:
    return tuple(p for p in ORDER if available(p))


def choose(cfg: dict) -> str | None:
    want = ALIASES.get(str(cfg.get("ai", {}).get("provider", "auto")).lower(), str(cfg.get("ai", {}).get("provider", "auto")).lower())
    if want in ("none", "off", "false", ""):
        return None
    if want in ORDER:
        if available(want):
            return want
        ui.warn(f"AI provider '{want}' isn't available here; looking for another one.")
    for p in ORDER:
        if available(p):
            return p
    return None


def _cli(cmd: list[str], workdir: Path, timeout: int, stdin: str | None) -> str | None:
    kw = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout + 30, cwd=workdir, **kw)
    if r.returncode != 0:
        ui.warn(f"AI error: {(r.stderr or r.stdout)[-300:].strip()}")
        return None
    return r.stdout


INSTRUCTION = "Follow the instructions in the input exactly. Do not create, edit or run anything. Reply with only the JSON object."


def ask(prompt: str, cfg: dict, workdir: Path, label: str = "Asking AI", schema: dict | None = None) -> str | None:
    """Returns the raw reply, or None (no AI, or it failed). Never raises."""
    provider = choose(cfg)
    if not provider:
        return None
    ai = cfg.get("ai", {})
    timeout, model = int(ai.get("timeout_sec", 180)), (ai.get("model") or "").strip()
    workdir.mkdir(parents=True, exist_ok=True)
    try:
        with ui.console.status(f"{label} ({NAMES[provider]})…"):
            if provider == "agy":
                # Antigravity's print mode ignores stdin, and a long -p argument can hit the Windows
                # command-length limit, so the prompt goes into a file in the work folder.
                (workdir / "ai_prompt.txt").write_text(prompt, encoding="utf-8")
                cmd = [shutil.which("agy") or shutil.which("antigravity")]
                if model:
                    cmd += ["--model", model]
                if schema:
                    sp = workdir / "ai_schema.json"
                    sp.write_text(json.dumps(schema), encoding="utf-8")
                    cmd += ["--json-schema", str(sp), "--output-format", "json"]
                cmd += ["--print-timeout", f"{timeout}s", "-p",
                        "Read the file ai_prompt.txt in the current folder and follow its instructions exactly. " + INSTRUCTION]
                out = _cli(cmd, workdir, timeout, None)
                if schema and out:
                    try:  # the json envelope carries the answer in structured_output / response
                        env = json.loads(out)
                        if env.get("structured_output") is not None:
                            return json.dumps(env["structured_output"])
                        return env.get("response") or out
                    except (json.JSONDecodeError, AttributeError):
                        pass
                return out
            if provider == "claude":
                cmd = [shutil.which("claude"), "-p", INSTRUCTION, "--output-format", "text"]
                if model:
                    cmd += ["--model", model]
                return _cli(cmd, workdir, timeout, prompt)
            if provider == "gemini-cli":
                cmd = [shutil.which("gemini")] + (["-m", model] if model else []) + ["-p", INSTRUCTION]
                return _cli(cmd, workdir, timeout, prompt)
            if provider == "gemini-api":
                m = model or "gemini-2.5-flash"
                req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                    data=json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                                     "generationConfig": {"responseMimeType": "application/json"}}).encode(),
                    headers={"Content-Type": "application/json", "x-goog-api-key": env_key("GEMINI_API_KEY")})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return json.load(resp)["candidates"][0]["content"]["parts"][0]["text"]
            if provider == "ollama":
                m = ai.get("ollama_model") or model or _ollama_models()[0]
                req = urllib.request.Request(
                    f"{OLLAMA_URL}/api/generate",
                    data=json.dumps({"model": m, "prompt": prompt, "stream": False, "format": "json"}).encode(),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return json.load(resp).get("response")
    except Exception as e:  # AI is optional; never block on it
        ui.warn(f"AI step failed ({type(e).__name__}: {str(e)[:160]}). Continuing without it.")
    return None


def parse_json(text: str | None):
    text = re.sub(r"```(?:json)?", "", text or "")
    a, b = text.find("{"), text.rfind("}")
    if a == -1 or b <= a:
        return None
    try:
        return json.loads(text[a:b + 1])
    except json.JSONDecodeError:
        return None
