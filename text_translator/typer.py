"""Paste translated text into the focused application and restore clipboard."""

import subprocess


def type_text(text: str, original_clipboard: str):
    """Copy translation to clipboard, paste it, then restore the original clipboard."""
    if not text:
        return

    try:
        # Copy translated text to clipboard
        subprocess.run(["pbcopy"], input=text, text=True, timeout=2)

        # Cmd+V to paste into focused app
        script = '''
        tell application "System Events"
            keystroke "v" using command down
        end tell
        '''
        subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=5,
        )

        # Restore previous clipboard after a short delay
        subprocess.run(["pbcopy"], input=original_clipboard, text=True, timeout=2)

    except subprocess.TimeoutExpired:
        print("Warning: typing timed out")
    except Exception as e:
        print(f"Warning: could not type text: {e}")
