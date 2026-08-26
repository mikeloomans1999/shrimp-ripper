"""Tests for desktop notification backend selection."""

from unittest.mock import Mock, patch

from shrimp_ripper.notifications import send_notification


@patch("shrimp_ripper.notifications.get_resource_path", return_value="/tmp/icon.png")
@patch("shrimp_ripper.notifications.subprocess.Popen")
@patch("shrimp_ripper.notifications.platform.system", return_value="Linux")
def test_linux_uses_notify_send(system: Mock, popen: Mock, resource: Mock) -> None:
    assert send_notification("Posture Alert", "Sit up", timeout=12)
    command = popen.call_args.args[0]
    assert command[-2:] == ["Posture Alert", "Sit up"]
    assert "--app-name=Shrimp Ripper" in command
    assert "--expire-time=12000" in command


@patch("shrimp_ripper.notifications._send_with_plyer", return_value=True)
@patch("shrimp_ripper.notifications.subprocess.Popen", side_effect=FileNotFoundError)
@patch("shrimp_ripper.notifications.platform.system", return_value="Linux")
def test_linux_falls_back_when_notify_send_is_missing(
    system: Mock, popen: Mock, plyer: Mock
) -> None:
    assert send_notification("Reminder", "Take a break")
    plyer.assert_called_once()
