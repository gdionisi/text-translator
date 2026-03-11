"""Ollama API integration for text translation."""

import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
import urllib.error

# Direct download URL for the macOS Ollama app
OLLAMA_MAC_ZIP_URL = "https://ollama.com/download/Ollama-darwin.zip"
OLLAMA_APP_PATH = "/Applications/Ollama.app"
OLLAMA_CLI_PATH = "/usr/local/bin/ollama"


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


def is_ollama_installed() -> bool:
    """Check if Ollama is available (CLI binary or .app)."""
    if shutil.which("ollama"):
        return True
    if os.path.exists(OLLAMA_APP_PATH):
        return True
    return False


def _ollama_bin() -> str:
    """Return the path to the ollama binary."""
    which = shutil.which("ollama")
    if which:
        return which
    # The .app bundles a CLI at this path
    app_cli = os.path.join(
        OLLAMA_APP_PATH,
        "Contents", "Resources", "ollama",
    )
    if os.path.exists(app_cli):
        return app_cli
    return "ollama"


def install_ollama(progress_callback=None) -> bool:
    """Download and install Ollama.app to /Applications. Returns True on success."""
    try:
        # Download to temp dir
        tmpdir = tempfile.mkdtemp()
        zip_path = os.path.join(tmpdir, "Ollama-darwin.zip")

        # Chunked download with progress
        req = urllib.request.Request(OLLAMA_MAC_ZIP_URL)
        with urllib.request.urlopen(req) as resp:
            total = int(resp.headers.get("Content-Length", 0))
            downloaded = 0
            chunk_size = 256 * 1024  # 256 KB
            with open(zip_path, "wb") as f:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback and total:
                        pct = int(downloaded * 100 / total)
                        progress_callback(f"⬇️ {pct}%")

        if progress_callback:
            progress_callback("Installing...")

        # Unzip
        subprocess.run(
            ["unzip", "-o", "-q", zip_path, "-d", tmpdir],
            check=True,
            timeout=60,
        )

        # Move to /Applications (remove old if exists)
        extracted_app = os.path.join(tmpdir, "Ollama.app")
        if not os.path.exists(extracted_app):
            print(f"Error: Ollama.app not found in {tmpdir}")
            return False

        if os.path.exists(OLLAMA_APP_PATH):
            shutil.rmtree(OLLAMA_APP_PATH)
        shutil.move(extracted_app, OLLAMA_APP_PATH)

        # Cleanup
        shutil.rmtree(tmpdir, ignore_errors=True)

        if progress_callback:
            progress_callback("Ollama installed!")

        return True
    except Exception as e:
        print(f"Failed to install Ollama: {e}")
        return False


def launch_ollama_app() -> bool:
    """Launch Ollama.app (starts the server automatically)."""
    try:
        subprocess.run(
            ["open", "-a", "Ollama"],
            check=True,
            timeout=10,
        )
        # Wait for the server to become available
        for _ in range(15):
            time.sleep(1)
            if is_ollama_running("http://localhost:11434"):
                return True
        return False
    except Exception:
        return False


def is_ollama_running(ollama_url: str) -> bool:
    """Check if the Ollama server is reachable."""
    try:
        req = urllib.request.Request(f"{ollama_url}/api/tags")
        with urllib.request.urlopen(req, timeout=3) as resp:
            resp.read()
        return True
    except Exception:
        return False


def is_model_available(ollama_url: str, model: str) -> bool:
    """Check if a specific model is pulled in Ollama."""
    try:
        req = urllib.request.Request(f"{ollama_url}/api/tags")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
        available = [m.get("name", "") for m in data.get("models", [])]
        return any(
            model == name or name.startswith(model + ":")
            for name in available
        )
    except Exception:
        return False


def pull_model(model: str, ollama_url: str = "http://localhost:11434",
               progress_callback=None) -> bool:
    """Pull a model using the Ollama API with progress. Returns True on success."""
    try:
        payload = json.dumps({"name": model}).encode()
        req = urllib.request.Request(
            f"{ollama_url}/api/pull",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=600) as resp:
            for line in resp:
                if not line.strip():
                    continue
                data = json.loads(line)
                if progress_callback and data.get("total"):
                    completed = data.get("completed", 0)
                    total = data["total"]
                    pct = int(completed * 100 / total)
                    progress_callback(f"⬇️ {pct}%")
                if data.get("status") == "success":
                    return True
        return True
    except Exception as e:
        print(f"Failed to pull model: {e}")
        return False
