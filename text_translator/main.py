"""Text Translator — macOS menu bar app for in-place translation using a local LLM."""

import threading

import rumps
from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
from pynput import keyboard

from text_translator.capturer import capture_selection
from text_translator.translator import translate, check_ollama
from text_translator.typer import type_text
from text_translator.config import (
    LANGUAGES,
    load_config,
    save_config,
    display_name,
    pynput_key,
    pynput_mods,
    key_name_from_pynput,
    is_modifier,
    modifier_name,
    format_hotkey,
)


class TextTranslatorApp(rumps.App):
    def __init__(self):
        super().__init__("Translator", title="T")
        self._config = load_config()
        self._translating = False
        self._capture_target = None
        self._held_mods: set[str] = set()

        # Build language submenu
        lang_items = []
        for lang in LANGUAGES:
            item = rumps.MenuItem(lang, callback=self._on_language_select)
            if lang == self._config["target_language"]:
                item.state = True
            lang_items.append(item)

        self.menu = [
            rumps.MenuItem("Translate Selection", callback=self._on_menu_translate),
            None,
            ("Target Language", lang_items),
            None,
            rumps.MenuItem("Status: Idle"),
            None,
            rumps.MenuItem("Set Hotkey", callback=self._on_set_hotkey),
            rumps.MenuItem("Help", callback=self._on_help),
        ]
        self._status_item = self.menu["Status: Idle"]
        self._update_menu_labels()

    def _update_menu_labels(self):
        hotkey = display_name(self._config["hotkey"])
        self.menu["Translate Selection"].title = f"Translate Selection ({hotkey})"
        self.menu["Set Hotkey"].title = f"Hotkey: {hotkey} (click to change)"

    def _on_language_select(self, sender):
        # Uncheck all, check selected
        for lang in LANGUAGES:
            self.menu["Target Language"][lang].state = False
        sender.state = True
        self._config["target_language"] = sender.title
        save_config(self._config)

    def _on_menu_translate(self, _):
        self._do_translate()

    def _on_set_hotkey(self, _):
        if self._translating:
            return
        self._capture_target = "hotkey"
        self.title = "⌨️"
        self._status_item.title = "Press a key combo for Hotkey..."

    def _on_help(self, _):
        hotkey = display_name(self._config["hotkey"])
        lang = self._config["target_language"]
        model = self._config["ollama_model"]
        rumps.alert(
            title="Text Translator — Help",
            message=(
                "Text Translator replaces selected text with its translation "
                "using a local LLM via Ollama.\n\n"
                "HOW TO USE\n"
                f"1. Select text in any app\n"
                f"2. Press {hotkey}\n"
                f"3. The text is replaced with the {lang} translation\n\n"
                "PREREQUISITES\n"
                "• Ollama must be running (brew install ollama && ollama serve)\n"
                f"• Model: {model} (ollama pull {model})\n"
                "• Accessibility permission for this app\n\n"
                "SETTINGS\n"
                "• Change target language via the menu bar\n"
                "• Change hotkey by clicking 'Set Hotkey' in the menu"
            ),
            ok="OK",
        )

    # ── Key capture mode ──────────────────────────────────────────────

    def _handle_capture(self, key):
        if self._capture_target is None:
            return False

        if is_modifier(key):
            return True

        name = key_name_from_pynput(key)
        if name is None:
            return True

        hotkey = format_hotkey(frozenset(self._held_mods), name)
        self._config["hotkey"] = hotkey
        save_config(self._config)
        self._capture_target = None
        self.title = "T"
        self._update_menu_labels()
        self._status_item.title = "Status: Idle"
        return True

    # ── Hotkey handling ───────────────────────────────────────────────

    def _on_press(self, key):
        mod = modifier_name(key)
        if mod:
            self._held_mods.add(mod)

        if self._handle_capture(key):
            return

        hotkey_str = self._config["hotkey"]
        target_key = pynput_key(hotkey_str)
        target_mods = pynput_mods(hotkey_str)
        if key == target_key and self._held_mods == set(target_mods):
            self._do_translate()

    def _on_release(self, key):
        mod = modifier_name(key)
        if mod:
            self._held_mods.discard(mod)

    # ── Translation flow ─────────────────────────────────────────────

    def _do_translate(self):
        if self._translating:
            return
        self._translating = True
        self.title = "⏳"
        self._status_item.title = "Status: Translating..."
        threading.Thread(target=self._translate_thread, daemon=True).start()

    def _translate_thread(self):
        try:
            # Capture selected text
            captured, original_clipboard = capture_selection()
            if not captured:
                print("No text selected.")
                self._finish()
                return

            print(f"Captured: {captured[:80]}...")

            # Translate
            translated = translate(
                captured,
                self._config["target_language"],
                self._config["ollama_model"],
                self._config["ollama_url"],
            )

            if translated:
                print(f"Translated: {translated[:80]}...")
                type_text(translated, original_clipboard)
            else:
                print("Translation returned empty result.")

        except Exception as e:
            print(f"Translation error: {e}")
        finally:
            self._finish()

    def _finish(self):
        self._translating = False
        self.title = "T"
        self._status_item.title = "Status: Idle"

    # ── App lifecycle ────────────────────────────────────────────────

    def start(self):
        # Global hotkey listener
        listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        )
        listener.daemon = True
        listener.start()

        # Check Ollama on startup
        if not check_ollama(self._config["ollama_url"], self._config["ollama_model"]):
            model = self._config["ollama_model"]
            rumps.alert(
                title="Ollama not available",
                message=(
                    f"Could not connect to Ollama or model '{model}' is not installed.\n\n"
                    "Please make sure:\n"
                    "1. Ollama is installed: brew install ollama\n"
                    f"2. Model is pulled: ollama pull {model}\n"
                    "3. Ollama is running: ollama serve\n\n"
                    "The app will still start — you can launch Ollama later."
                ),
                ok="OK",
            )

        self.run()


def main():
    NSApplication.sharedApplication().setActivationPolicy_(
        NSApplicationActivationPolicyAccessory
    )
    app = TextTranslatorApp()
    app.start()


if __name__ == "__main__":
    main()
