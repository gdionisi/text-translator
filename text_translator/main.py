"""Text Translator — macOS menu bar app for in-place translation using a local LLM."""

import threading

import rumps
from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
from pynput import keyboard

from text_translator.capturer import capture_selection
from text_translator.translator import (
    translate,
    is_ollama_installed,
    is_ollama_running,
    is_model_available,
    install_ollama,
    launch_ollama_app,
    pull_model,
)
from text_translator.typer import type_text
from text_translator.config import (
    LANGUAGES,
    MODELS,
    load_config,
    save_config,
    display_name,
    pynput_key,
    pynput_mods,
    key_name_from_pynput,
    is_modifier,
    modifier_name,
    format_hotkey,
    model_size,
)


class TextTranslatorApp(rumps.App):
    def __init__(self):
        super().__init__("Translator", title="T")
        self._config = load_config()
        self._translating = False
        self._ready = False
        self._capture_target = None
        self._held_mods: set[str] = set()

        # Build language submenu
        lang_items = []
        for lang in LANGUAGES:
            item = rumps.MenuItem(lang, callback=self._on_language_select)
            if lang == self._config["target_language"]:
                item.state = True
            lang_items.append(item)

        # Build model submenu
        model_items = []
        for tag, label, _ in MODELS:
            item = rumps.MenuItem(label, callback=self._on_model_select)
            if tag == self._config["ollama_model"]:
                item.state = True
            model_items.append(item)

        self.menu = [
            rumps.MenuItem("Translate Selection", callback=self._on_menu_translate),
            None,
            ("Target Language", lang_items),
            ("Model", model_items),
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
        for lang in LANGUAGES:
            self.menu["Target Language"][lang].state = False
        sender.state = True
        self._config["target_language"] = sender.title
        save_config(self._config)

    def _on_model_select(self, sender):
        for _, label, _ in MODELS:
            self.menu["Model"][label].state = False
        sender.state = True
        # Resolve tag from label
        for tag, label, _ in MODELS:
            if label == sender.title:
                self._config["ollama_model"] = tag
                break
        save_config(self._config)
        # The new model may need to be downloaded on next translation
        self._ready = False
        self._setup_and_ready()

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
        rumps.alert(
            title="Text Translator — Help",
            message=(
                "Text Translator replaces selected text with its translation "
                "using a local LLM via Ollama. Everything runs locally.\n\n"
                "HOW TO USE\n"
                f"1. Select text in any app\n"
                f"2. Press {hotkey}\n"
                f"3. The text is replaced with the {lang} translation\n\n"
                "SETTINGS\n"
                "• Change target language via the menu bar\n"
                "• Change model via the menu bar (larger = better but slower)\n"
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
        if self._translating or not self._ready:
            return
        self._translating = True
        self.title = "⏳"
        self._status_item.title = "Status: Translating..."
        threading.Thread(target=self._translate_thread, daemon=True).start()

    def _translate_thread(self):
        try:
            captured, original_clipboard = capture_selection()
            if not captured:
                print("No text selected.")
                self._finish()
                return

            print(f"Captured: {captured[:80]}...")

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

    # ── Setup flow ───────────────────────────────────────────────────

    def _set_status(self, title, status):
        self.title = title
        self._status_item.title = status

    def _pick_model(self) -> bool:
        """Show model picker dialog. Returns True if user picked one."""
        window = rumps.Window(
            title="Choose a Translation Model",
            message=(
                "Pick the model that best fits your Mac.\n"
                "You can change this later from the menu bar.\n\n"
                "Recommended: Gemma 3 4B for most Macs."
            ),
            ok=None,
            cancel="Cancel",
            dimensions=(0, 0),
        )
        window.add_buttons([label for _, label, _ in MODELS])
        response = window.run()

        if response.clicked == 0:
            return False

        chosen_idx = response.clicked - 2
        if 0 <= chosen_idx < len(MODELS):
            self._config["ollama_model"] = MODELS[chosen_idx][0]
            save_config(self._config)
            for _, label, _ in MODELS:
                self.menu["Model"][label].state = False
            self.menu["Model"][MODELS[chosen_idx][1]].state = True

        return True

    def _setup(self) -> bool:
        """Ensure Ollama is installed, running, and model is available.

        Single linear flow: install Ollama → launch → pick model → download.
        Returns True if ready.
        """
        url = self._config["ollama_url"]

        # Step 1: Install Ollama if needed
        if not is_ollama_installed():
            response = rumps.alert(
                title="Welcome to Text Translator!",
                message=(
                    "This app translates selected text in any app using a "
                    "local AI model. Everything runs on your Mac — nothing "
                    "is sent to the internet.\n\n"
                    "A one-time setup is needed to download the AI engine "
                    "and a translation model. This requires an internet "
                    "connection."
                ),
                ok="Get Started",
                cancel="Quit",
            )
            if response != 1:
                return False

            self._set_status("⬇️", "Status: Installing AI engine...")
            print("Installing Ollama...")

            success = self._run_in_background(
                install_ollama,
                lambda msg: self._set_status(msg, f"Status: {msg}"),
            )
            if not success:
                rumps.alert(
                    title="Installation Failed",
                    message=(
                        "Could not install the AI engine.\n\n"
                        "Please check your internet connection and try again."
                    ),
                    ok="OK",
                )
                return False

        # Step 2: Launch Ollama if not running
        if not is_ollama_running(url):
            self._set_status("...", "Status: Starting AI engine...")
            print("Starting Ollama...")

            success = self._run_in_background(launch_ollama_app)
            if not success:
                rumps.alert(
                    title="Cannot Start AI Engine",
                    message=(
                        "The AI engine is installed but couldn't start.\n\n"
                        "Try opening Ollama from your Applications folder, "
                        "then relaunch Text Translator."
                    ),
                    ok="OK",
                )
                return False

        # Step 3: Pick and download model if not available
        model = self._config["ollama_model"]
        if not is_model_available(url, model):
            if not self._pick_model():
                return False
            model = self._config["ollama_model"]

            self._set_status("⬇️ 0%", f"Status: Downloading model (~{model_size(model)})...")
            print(f"Pulling model {model}...")

            success = self._run_in_background(
                pull_model, model, url,
                lambda msg: self._set_status(msg, f"Status: {msg}"),
            )
            if not success:
                rumps.alert(
                    title="Download Failed",
                    message=(
                        f"Failed to download the translation model.\n\n"
                        "Please check your internet connection and try again."
                    ),
                    ok="OK",
                )
                return False

            print(f"Model {model} downloaded successfully.")

        return True

    def _run_in_background(self, fn, *args):
        """Run fn(*args) in a thread, return result. Keeps UI responsive."""
        result = [None]
        error = [None]
        done = threading.Event()

        def worker():
            try:
                result[0] = fn(*args)
            except Exception as e:
                error[0] = e
            finally:
                done.set()

        threading.Thread(target=worker, daemon=True).start()

        # Pump the run loop while waiting so UI stays responsive
        from AppKit import NSRunLoop, NSDate
        while not done.is_set():
            NSRunLoop.currentRunLoop().runUntilDate_(
                NSDate.dateWithTimeIntervalSinceNow_(0.05)
            )

        if error[0]:
            raise error[0]
        return result[0]

    def _setup_and_ready(self):
        """Run setup on main thread and mark ready on success, quit on failure."""
        if self._setup():
            self._ready = True
            self.title = "T"
            self._status_item.title = "Status: Idle"
            hotkey = display_name(self._config["hotkey"])
            rumps.notification(
                title="Text Translator",
                subtitle="Ready!",
                message=f"Select text and press {hotkey} to translate.",
            )
        else:
            rumps.quit_application()

    # ── App lifecycle ────────────────────────────────────────────────

    def _initial_setup(self, timer):
        """Called once on the main thread after the run loop starts."""
        timer.stop()
        self._setup_and_ready()

    def start(self):
        # Global hotkey listener
        listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        )
        listener.daemon = True
        listener.start()

        # Defer setup so the run loop is active and UI updates work
        timer = rumps.Timer(self._initial_setup, 0.5)
        timer.start()

        self.run()


def main():
    NSApplication.sharedApplication().setActivationPolicy_(
        NSApplicationActivationPolicyAccessory
    )
    app = TextTranslatorApp()
    app.start()


if __name__ == "__main__":
    main()
