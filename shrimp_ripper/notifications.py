"""Cross-platform desktop notifications for Shrimp Ripper."""

import logging
import platform
import subprocess
from typing import Optional

from shrimp_ripper.utils import get_resource_path

LOGGER = logging.getLogger(__name__)


def send_notification(title: str, message: str, timeout: int = 10) -> bool:
    """Send a desktop notification, returning whether a backend accepted it."""
    icon_path = get_resource_path("shrimp_ripper/gui/icon.png")

    # notify-send is more dependable than Plyer's Linux DBus backend in a
    # frozen application and also gives the shell the correct application ID.
    if platform.system() == "Linux":
        command = [
            "notify-send",
            "--app-name=Shrimp Ripper",
            f"--expire-time={max(1, timeout) * 1000}",
            f"--icon={icon_path}",
            title,
            message,
        ]
        try:
            subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except OSError:
            LOGGER.debug("notify-send is unavailable; falling back to Plyer")

    return _send_with_plyer(title, message, timeout, icon_path)


def _send_with_plyer(
    title: str, message: str, timeout: int, icon_path: Optional[str]
) -> bool:
    """Use Plyer on Windows/macOS and as a Linux fallback."""
    try:
        from plyer import notification

        notification.notify(
            title=title,
            message=message,
            app_name="Shrimp Ripper",
            app_icon=icon_path,
            timeout=timeout,
        )
        return True
    except Exception:
        LOGGER.exception("Desktop notification could not be delivered")
        return False
