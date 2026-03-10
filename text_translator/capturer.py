"""Capture selected text from the focused application via Cmd+C."""

import subprocess
import time


def capture_selection() -> tuple[str | None, str]:
    """Capture the currently selected text.

    Returns (captured_text, original_clipboard).
    captured_text is None if nothing was captured.
    """
    # Save current clipboard
    original_clipboard = subprocess.run(
        ["pbpaste"], capture_output=True, text=True, timeout=2
    ).stdout

    # Clear clipboard so we can detect if Cmd+C worked
    subprocess.run(["pbcopy"], input="", text=True, timeout=2)

    # Simulate Cmd+C via AppleScript
    script = '''
    tell application "System Events"
        keystroke "c" using command down
    end tell
    '''
    subprocess.run(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
        timeout=5,
    )

    # Wait for clipboard to update
    time.sleep(0.15)

    # Read clipboard
    captured = subprocess.run(
        ["pbpaste"], capture_output=True, text=True, timeout=2
    ).stdout

    if not captured:
        # Nothing was selected — restore original clipboard
        subprocess.run(["pbcopy"], input=original_clipboard, text=True, timeout=2)
        return None, original_clipboard

    return captured, original_clipboard
