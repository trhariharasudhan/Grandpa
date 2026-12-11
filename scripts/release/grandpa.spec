# PyInstaller spec: one folder, two programs sharing it.
#
#   Grandpa.exe  -- no console: double-click opens the desktop app.
#   grandpa.exe  -- console: the terminal chat and every command
#                   (the installer puts this folder on PATH).
#
# Plus models\Modelfile.* so `grandpa model setup` can build Grandpa's own
# models on a user's PC. Build with scripts\release\build_exe.ps1.
# ruff: noqa
import os

from PyInstaller.utils.hooks import (
    collect_all,
    collect_data_files,
    collect_submodules,
    copy_metadata,
)

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
ICON = os.path.join(ROOT, "assets", "brand", "grandpa.ico")

wv_datas, wv_binaries, wv_hidden = collect_all("webview")
# copy_metadata: `grandpa --version` reads the version from the package metadata.
datas = collect_data_files("grandpa") + copy_metadata("grandpa") + wv_datas + [(os.path.join(ROOT, "models"), "models")]
hidden = collect_submodules("grandpa") + wv_hidden

# Voice packages carry data files PyInstaller does not find on its own. Without
# them the installed orb died on its first spoken reply (Piper's espeak-ng-data
# missing: espeak exits the process), "Hey Grandpa" had no wake-word models and
# faster-whisper had no speech-detection model. Optional: skipped if absent.
for _voice_pkg in ("piper", "faster_whisper", "openwakeword"):
    try:
        datas += collect_data_files(_voice_pkg)
        hidden += collect_submodules(_voice_pkg)
    except Exception as exc:  # package not installed in this build env
        print(f"spec: {_voice_pkg} data not collected: {exc}")

a = Analysis(
    [os.path.join(ROOT, "scripts", "release", "grandpa_exe.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=wv_binaries,
    datas=datas,
    hiddenimports=hidden,
    excludes=["torch", "tensorflow"],
    noarchive=False,
)
pyz = PYZ(a.pure)

app_exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Grandpa",
              icon=ICON, console=False)
cli_exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="grandpa-cli",
              icon=ICON, console=True)

coll = COLLECT(app_exe, cli_exe, a.binaries, a.datas, name="Grandpa")
