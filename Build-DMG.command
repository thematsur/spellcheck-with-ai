#!/bin/bash
set -e
cd "$(dirname "$0")"
export PATH="/opt/local/bin:/opt/local/sbin:/usr/local/bin:$PATH"
P="$(command -v python3)"
"$P" -c 'import tkinter; import ctypes'
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
APP="$WORK/SpellCheck with AI.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp app.py report_import.py updater.py release.json "$APP/Contents/Resources/"
cp AppIcon.icns "$APP/Contents/Resources/"
mkdir -p "$APP/Contents/Resources/dictionaries"
for name in az.aff az.dic en_US.aff en_US.dic LICENSE-az.txt LICENSE-en_US.txt; do cp "dictionaries/$name" "$APP/Contents/Resources/dictionaries/"; done
cp LICENSE PRIVACY.md THIRD_PARTY_NOTICES.md DISCLAIMER.md SECURITY.md "$APP/Contents/Resources/"
cp -R Documentation "$APP/Contents/Resources/"
cat > "$APP/Contents/MacOS/AzeriSpellCheck" <<EOF
#!/bin/bash
export PATH="/opt/local/bin:/opt/local/sbin:/usr/local/bin:\$PATH"
exec "$P" "\$(dirname "\$0")/../Resources/app.py" "\$@"
EOF
chmod +x "$APP/Contents/MacOS/AzeriSpellCheck"
cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>SpellCheck with AI</string><key>CFBundleDisplayName</key><string>SpellCheck with AI</string><key>CFBundleIdentifier</key><string>net.islamiclibrary.azerispellcheck</string><key>CFBundleExecutable</key><string>AzeriSpellCheck</string><key>CFBundlePackageType</key><string>APPL</string><key>CFBundleVersion</key><string>3.1.10</string><key>CFBundleShortVersionString</key><string>3.1.10</string><key>LSMinimumSystemVersion</key><string>11.0</string><key>NSHighResolutionCapable</key><true/>
<key>CFBundleIconFile</key><string>AppIcon.icns</string>
<key>CFBundleDocumentTypes</key><array><dict><key>CFBundleTypeName</key><string>Word and text documents</string><key>CFBundleTypeRole</key><string>Editor</string><key>LSHandlerRank</key><string>Alternate</string><key>LSItemContentTypes</key><array><string>org.openxmlformats.wordprocessingml.document</string><string>public.plain-text</string></array></dict></array>
</dict></plist>
EOF
ln -s /Applications "$WORK/Applications"
/usr/bin/hdiutil create -ov -volname 'SpellCheck with AI' -srcfolder "$WORK" -format UDZO "$HOME/Desktop/SpellCheck-with-AI-3.1.10.dmg"
echo 'DMG created on Desktop.'
read -p 'Press Enter to close...'
