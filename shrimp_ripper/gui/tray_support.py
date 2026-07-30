"""Desktop environment compatibility checks for the system tray."""

import os
import sys
from typing import Mapping, Optional


def supports_legacy_system_tray(
    platform: Optional[str] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> bool:
    """Return whether pystray's available backend can safely dock an icon."""
    current_platform = platform if platform is not None else sys.platform
    current_environ = environ if environ is not None else os.environ

    if not current_platform.startswith("linux"):
        return True

    session_type = current_environ.get("XDG_SESSION_TYPE", "").lower()
    desktop = current_environ.get("XDG_CURRENT_DESKTOP", "").lower()

    # pystray falls back to its legacy Xorg protocol on these sessions. GNOME
    # does not provide that tray, and updating the undocked icon can block Tk.
    return session_type != "wayland" and "gnome" not in desktop
