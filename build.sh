#!/bin/bash
set -e

echo "=== Building Text Translator.app ==="

# Ensure pyinstaller is available
if ! command -v pyinstaller &> /dev/null; then
    echo "Installing PyInstaller..."
    pip install pyinstaller
fi

# Clean previous builds
rm -rf build/ dist/

# Build
pyinstaller text_translator.spec

echo ""
echo "=== Build complete! ==="
echo "App location: dist/Text Translator.app"
echo ""
echo "To distribute, zip it:"
echo "  cd dist && zip -r 'Text Translator.zip' 'Text Translator.app'"
