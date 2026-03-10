"""PyInstaller spec file for Text Translator."""

a = Analysis(
    ["text_translator/main.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        "text_translator.capturer",
        "text_translator.translator",
        "text_translator.typer",
        "text_translator.config",
        "pynput",
        "pynput.keyboard",
        "pynput.keyboard._darwin",
        "rumps",
        "AppKit",
        "Quartz",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TextTranslator",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="TextTranslator",
)

app = BUNDLE(
    coll,
    name="Text Translator.app",
    icon=None,  # Add icon.icns here if you have one
    bundle_identifier="com.ficha.text-translator",
    info_plist={
        "CFBundleName": "Text Translator",
        "CFBundleDisplayName": "Text Translator",
        "CFBundleVersion": "0.1.0",
        "CFBundleShortVersionString": "0.1.0",
        "LSUIElement": True,  # Hide from Dock
    },
)
