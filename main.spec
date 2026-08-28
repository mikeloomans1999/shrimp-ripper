# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller definition for the Shrimp Ripper desktop application."""

import os
import site
import sys

from PyInstaller.utils.hooks import copy_metadata


hidden_imports = [
    "cv2",
    "mediapipe",
    "PIL",
    "PIL.ImageTk",
    "PIL._tkinter_finder",
    "customtkinter",
    "plyer",
    "pystray",
    "pystray._xorg",
    "pystray._appindicator",
    "pystray._util.gtk",
    "gi",
    "gi.repository.GLib",
    "gi.repository.GObject",
    "gi.repository.Gtk",
    "gi.repository.AyatanaAppIndicator3",
    "mediapipe.tasks.python.vision",
]

mediapipe_c_path = None
for site_packages in site.getsitepackages():
    candidate = os.path.join(site_packages, "mediapipe", "tasks", "c")
    if os.path.isdir(candidate):
        mediapipe_c_path = candidate
        break

binaries = []
if mediapipe_c_path is not None:
    binaries.append(
        (os.path.join(mediapipe_c_path, "libmediapipe.so"), "mediapipe/tasks/c")
    )

datas = [
    ("shrimp_ripper/models/pose_landmarker.task", "shrimp_ripper/models/"),
    ("shrimp_ripper/models/face_landmarker.task", "shrimp_ripper/models/"),
    ("shrimp_ripper/fonts/DejaVuSans-Bold.ttf", "shrimp_ripper/fonts/"),
    ("shrimp_ripper/fonts/arialbd.ttf", "shrimp_ripper/fonts/"),
    ("shrimp_ripper/audio/posture_tone.wav", "shrimp_ripper/audio/"),
    ("shrimp_ripper/gui/icons/levels/*.png", "shrimp_ripper/gui/icons/levels/"),
    ("shrimp_ripper/gui/icons/spinner/*.png", "shrimp_ripper/gui/icons/spinner/"),
    ("shrimp_ripper/gui/icon.png", "shrimp_ripper/gui/"),
    ("shrimp_ripper/gui/icon-512.png", "shrimp_ripper/gui/"),
    ("shrimp_ripper/gui/icon.svg", "shrimp_ripper/gui/"),
    ("shrimp_ripper/gui/icon.ico", "shrimp_ripper/gui/"),
]
datas += copy_metadata("mediapipe")

excludes = [
    "tensorflow",
    "torch",
    "torchvision",
    "jupyter",
    "IPython",
    "notebook",
    "transformers",
    "dask",
    "fastai",
    "numba",
    "spacy",
    "pandas",
    "scipy",
    "sklearn",
    "PyQt5",
]

a = Analysis(
    ["shrimp_ripper/main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

platform_exe_options = {}
if sys.platform.startswith("win") or sys.platform == "darwin":
    platform_exe_options["icon"] = "shrimp_ripper/gui/icon.ico"

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ShrimpRipper",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    **platform_exe_options,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="ShrimpRipper",
)
