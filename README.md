You ship the needed .so libraries alongside your app.

Tools:

linuxdeployqt
AppImage

Typical flow:

linuxdeployqt your_app -appimage

✔ Pros:

Works on most Linux systems
No manual install required

✖ Cons:

Larger binary
Slight complexity in setup

So the rule is:

If you ship a PySide6 desktop app on Linux, you must handle Qt/XCB dependencies yourself.

What your PySide6 app actually depends on

Even if your Python code is fine, the binary layer (Qt) still needs:

libxcb-cursor
libxkbcommon-x11
other libxcb-* libs

These are not bundled by PySide6 or PyInstaller by default.

Best distribution approaches (for PySide6)
✅ 1. PyInstaller + system dependency requirement (quick but fragile)

You build:

pyinstaller main.py --onefile

Then tell users:

sudo apt install libxcb-cursor0

✔ Fast to set up
✖ Not reliable for clients (they will hit errors)