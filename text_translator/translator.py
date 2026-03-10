"""Ollama API integration for text translation."""

import json
import urllib.request
import urllib.error


def translate(text: str, target_language: str, model: str, ollama_url: str) -> str:
    """Translate text using Ollama. Returns the translated text."""
    prompt = (
        f"Translate the following text to {target_language}. "
        f"Output ONLY the translation, nothing else.\n\n{text}"
    )

    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
    }).encode()

    req = urllib.request.Request(
        f"{ollama_url}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )

    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.loads(resp.read())

    return result.get("response", "").strip()


def check_ollama(ollama_url: str, model: str) -> bool:
    """Check if Ollama is running and the model is available."""
    try:
        req = urllib.request.Request(f"{ollama_url}/api/tags")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
        available = [m.get("name", "") for m in data.get("models", [])]
        # Match with or without tag suffix (e.g. "gemma3:4b" matches "gemma3:4b")
        return any(model == name or name.startswith(model + ":") or model.startswith(name.split(":")[0] + ":") for name in available)
    except Exception:
        return False
