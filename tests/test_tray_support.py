"""Tests for desktop tray compatibility detection."""

import pytest

from shrimp_ripper.gui.tray_support import (
    supports_legacy_system_tray,
    supports_system_tray,
)


@pytest.mark.parametrize(
    ("session_type", "desktop"),
    [
        ("wayland", "ubuntu:GNOME"),
        ("x11", "GNOME"),
        ("wayland", "KDE"),
    ],
)
def test_linux_sessions_without_legacy_tray_are_disabled(session_type, desktop):
    environ = {"XDG_SESSION_TYPE": session_type, "XDG_CURRENT_DESKTOP": desktop}

    assert not supports_legacy_system_tray("linux", environ)


def test_linux_x11_desktop_with_legacy_tray_is_supported():
    environ = {"XDG_SESSION_TYPE": "x11", "XDG_CURRENT_DESKTOP": "XFCE"}

    assert supports_legacy_system_tray("linux", environ)


def test_non_linux_platform_is_supported():
    assert supports_legacy_system_tray("win32", {})


@pytest.mark.parametrize(
    "backend_module", ["pystray._appindicator", "pystray._gtk"]
)
def test_dbus_backed_trays_are_supported_regardless_of_session(backend_module):
    # AppIndicator/GTK talk to the desktop over D-Bus, so they work even in
    # sessions (e.g. GNOME on Wayland) where the legacy tray does not.
    environ = {"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}
    assert supports_system_tray(backend_module, "linux", environ)


def test_dummy_backend_is_never_supported():
    assert not supports_system_tray("pystray._dummy", "win32", {})


def test_xorg_backend_falls_back_to_legacy_check():
    environ = {"XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}
    assert not supports_system_tray("pystray._xorg", "linux", environ)

    environ = {"XDG_SESSION_TYPE": "x11", "XDG_CURRENT_DESKTOP": "XFCE"}
    assert supports_system_tray("pystray._xorg", "linux", environ)
