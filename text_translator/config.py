"""Configuration management for Text Translator."""

import json
import os

from pynput import keyboard

CONFIG_DIR = os.path.expanduser("~/Library/Application Support/TextTranslator")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

LANGUAGES = ["French", "English", "Spanish", "German", "Portuguese", "Italian"]

# Available Gemma 3 models: (ollama_tag, display_label, approximate_size)
MODELS = [
    ("gemma3:1b", "Gemma 3 1B — 815 MB", "815 MB"),
    ("gemma3:4b", "Gemma 3 4B — 3.3 GB", "3.3 GB"),
    ("gemma3:12b", "Gemma 3 12B — 8.1 GB", "8.1 GB"),
    ("gemma3:27b", "Gemma 3 27B — 17 GB", "17 GB"),
]

MODEL_TAGS = [m[0] for m in MODELS]


def model_label(tag: str) -> str:
    """Get the display label for a model tag."""
    for t, label, _ in MODELS:
        if t == tag:
            return label
    return tag


def model_size(tag: str) -> str:
    """Get the approximate download size for a model tag."""
    for t, _, size in MODELS:
        if t == tag:
            return size
    return "unknown"

DEFAULT_CONFIG = {
    "hotkey": "cmd+shift+t",
    "target_language": "French",
    "ollama_model": "gemma3:4b",
    "ollama_url": "http://localhost:11434",
}

# Modifier names recognized in hotkey combos
MODIFIER_NAMES = ("cmd", "ctrl", "alt", "shift")

# pynput modifier keys -> modifier name (left and right variants)
_PYNPUT_MODIFIERS = {
    keyboard.Key.cmd: "cmd",
    keyboard.Key.cmd_r: "cmd",
    keyboard.Key.ctrl: "ctrl",
    keyboard.Key.ctrl_r: "ctrl",
    keyboard.Key.alt: "alt",
    keyboard.Key.alt_r: "alt",
    keyboard.Key.shift: "shift",
    keyboard.Key.shift_r: "shift",
}

# Special key mapping: config_name -> (display_name, pynput_key)
_KEY_INFO = {
    "escape": ("Escape", keyboard.Key.esc),
    "return": ("Return", keyboard.Key.enter),
    "tab": ("Tab", keyboard.Key.tab),
    "space": ("Space", keyboard.Key.space),
    "delete": ("Delete", keyboard.Key.delete),
    "f1": ("F1", keyboard.Key.f1),
    "f2": ("F2", keyboard.Key.f2),
    "f3": ("F3", keyboard.Key.f3),
    "f4": ("F4", keyboard.Key.f4),
    "f5": ("F5", keyboard.Key.f5),
    "f6": ("F6", keyboard.Key.f6),
    "f7": ("F7", keyboard.Key.f7),
    "f8": ("F8", keyboard.Key.f8),
    "f9": ("F9", keyboard.Key.f9),
    "f10": ("F10", keyboard.Key.f10),
    "f11": ("F11", keyboard.Key.f11),
    "f12": ("F12", keyboard.Key.f12),
}

# macOS virtual keycodes for character keys
_CHAR_KEYCODES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7,
    "c": 8, "v": 9, "b": 11, "q": 12, "w": 13, "e": 14, "r": 15,
    "y": 16, "t": 17, "o": 31, "u": 32, "i": 34, "p": 35, "l": 37,
    "j": 38, "k": 40, "n": 45, "m": 46,
    "1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "6": 22, "7": 26,
    "8": 28, "9": 25, "0": 29,
    "-": 27, "=": 24, "[": 33, "]": 30, ";": 41, "'": 39, ",": 43,
    ".": 47, "/": 44, "\\": 42, "`": 50,
}

# Reverse lookup: pynput special key -> key name
_PYNPUT_TO_NAME = {info[1]: name for name, info in _KEY_INFO.items()}

# Display names for modifiers
_MOD_DISPLAY = {"cmd": "Cmd", "ctrl": "Ctrl", "alt": "Alt", "shift": "Shift"}


# ── Hotkey parsing ────────────────────────────────────────────────────

def parse_hotkey(hotkey_str: str) -> tuple[frozenset[str], str]:
    """Parse 'cmd+shift+t' -> (frozenset({'cmd', 'shift'}), 't')."""
    parts = hotkey_str.split("+")
    mods = frozenset(p for p in parts[:-1] if p in MODIFIER_NAMES)
    key = parts[-1]
    return mods, key


def format_hotkey(mods: frozenset[str], key: str) -> str:
    """Format (frozenset({'cmd', 'shift'}), 't') -> 'cmd+shift+t'."""
    parts = sorted(mods) + [key]
    return "+".join(parts)


def _is_valid_key(name: str) -> bool:
    return name in _KEY_INFO or name in _CHAR_KEYCODES


def _is_valid_hotkey(hotkey_str: str) -> bool:
    mods, key = parse_hotkey(hotkey_str)
    return _is_valid_key(key) and all(m in MODIFIER_NAMES for m in mods)


# ── Config I/O ────────────────────────────────────────────────────────

def load_config() -> dict:
    """Load config from disk, falling back to defaults for missing/invalid keys."""
    config = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_FILE) as f:
            saved = json.load(f)
        if _is_valid_hotkey(saved.get("hotkey", "")):
            config["hotkey"] = saved["hotkey"]
        if saved.get("target_language") in LANGUAGES:
            config["target_language"] = saved["target_language"]
        if saved.get("ollama_model") in MODEL_TAGS:
            config["ollama_model"] = saved["ollama_model"]
        if saved.get("ollama_url"):
            config["ollama_url"] = saved["ollama_url"]
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return config


def save_config(config: dict):
    """Save config to disk."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


# ── Key info helpers ──────────────────────────────────────────────────

def display_name(hotkey_str: str) -> str:
    """Get human-readable display name for a hotkey string."""
    mods, key = parse_hotkey(hotkey_str)
    info = _KEY_INFO.get(key)
    if info:
        key_display = info[0]
    elif key in _CHAR_KEYCODES:
        key_display = key.upper()
    else:
        key_display = key
    if mods:
        mod_parts = [_MOD_DISPLAY.get(m, m) for m in sorted(mods)]
        return "+".join(mod_parts + [key_display])
    return key_display


def pynput_key(hotkey_str: str):
    """Get pynput Key/KeyCode for the base key of a hotkey string."""
    _, key = parse_hotkey(hotkey_str)
    info = _KEY_INFO.get(key)
    if info:
        return info[1]
    if key in _CHAR_KEYCODES:
        return keyboard.KeyCode.from_char(key)
    return None


def pynput_mods(hotkey_str: str) -> frozenset[str]:
    """Get the modifier names for a hotkey string."""
    mods, _ = parse_hotkey(hotkey_str)
    return mods


def is_modifier(key) -> bool:
    return key in _PYNPUT_MODIFIERS


def modifier_name(key) -> str | None:
    return _PYNPUT_MODIFIERS.get(key)


def key_name_from_pynput(key) -> str | None:
    """Get config key name from a pynput non-modifier key."""
    name = _PYNPUT_TO_NAME.get(key)
    if name:
        return name
    if isinstance(key, keyboard.KeyCode) and key.char:
        char = key.char.lower()
        if char in _CHAR_KEYCODES:
            return char
    return None
