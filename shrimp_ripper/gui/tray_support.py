"""Desktop environment compatibility checks for the system tray."""

import os
import sys


def supports_legacy_system_tray(
    platform: str = None,
    environ: dict = None,
) -> bool:
    """Return whether pystray's available backend can safely dock an icon."""
    current_platform = platform if platform is not None else sys.platform
    current_environ = environ if environ is not None else os.environ

    if not current_platform.startswith("linux"):
        return True

    session_type = current_environ.get("XDG_SESSION_TYPE", "").lower()
    desktop = current_environ.get("XDG_CURRENT_DESKTOP", "").lower()

    # pystray falls back to its legacy Xorg protocol when the AppIndicator/GTK
    # backend is unavailable (no PyGObject). GNOME does not provide that
    # legacy tray on either X11 or Wayland, and updating an undocked icon can
    # block Tk, so we refuse to use it there.
    return session_type != "wayland" and "gnome" not in desktop


def supports_system_tray(
    icon_backend_module: str,
    platform: str = None,
    environ: dict = None,
) -> bool:
    """Return whether a pystray icon using ``icon_backend_module`` can dock.

    The AppIndicator and GTK backends talk to the desktop over D-Bus and work
    regardless of session type or desktop environment (as long as an
    indicator host, e.g. GNOME's AppIndicator extension, is present). Only
    the legacy Xorg backend needs the desktop-specific compatibility check.
    """
    if icon_backend_module in ("pystray._appindicator", "pystray._gtk"):
        return True
    if icon_backend_module == "pystray._dummy":
        return False

    return supports_legacy_system_tray(platform, environ)
