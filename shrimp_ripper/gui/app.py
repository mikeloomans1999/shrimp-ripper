import os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"  # Suppress TF logs
os.environ["GLOG_minloglevel"] = "3"  # Suppress Google logging
os.environ["OPENCV_LOG_LEVEL"] = "OFF"  # Suppress OpenCV logging

import time
import threading
from collections import deque
from PIL import Image, ImageDraw, ImageFont
import pystray
from pystray import MenuItem as item

import customtkinter as ctk
import tkinter as tk

from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer
from shrimp_ripper.computer_vision.posture_scoring import (
    ISSUE_LABELS,
    update_bad_posture_state,
)
from shrimp_ripper.database.db_logic import Database
from shrimp_ripper.eyes.reminders import ReminderManager
from shrimp_ripper.gui.constants import COLORS, FONT_FAMILY, GAMIFICATION
from shrimp_ripper.gui.camera_lifecycle import calibrate_and_manage_camera
from shrimp_ripper.gui.frames.about_frame import AboutFrame
from shrimp_ripper.gui.frames.dashboard_frame import DashboardFrame
from shrimp_ripper.gui.frames.feed_frame import FeedFrame
from shrimp_ripper.gui.frames.settings_frame import SettingsFrame
from shrimp_ripper.gui.frames.reminders_frame import RemindersFrame
from shrimp_ripper.gui.sidebar import Sidebar
from shrimp_ripper.gui.tray_support import supports_legacy_system_tray
from shrimp_ripper.notifications import send_notification
from shrimp_ripper.utils import get_resource_path


class ShrimpRipperApp(ctk.CTk):
    def __init__(self):
        super().__init__(className="ShrimpRipper")
        self.title("Shrimp Ripper")
        self.geometry("1100x700")
        self.minsize(900, 620)
        ctk.set_appearance_mode("light")

        self._icon_photo = tk.PhotoImage(
            file=get_resource_path("shrimp_ripper/gui/icon.png")
        )
        self.iconphoto(True, self._icon_photo)

        self.font_family = FONT_FAMILY
        self.configure(fg_color=COLORS["bg"])

        # Settings
        self.settings = {
            "enable_sound": True,
            "use_brightness": False,
            "low_annoyance": False,
            "threshold": 60.0,
            "grace_period": 30,
            "fps": 5,
            "show_video": False,
            "reminders_enabled": True,
            "reminder_interval": 30,  # Default 30 minutes
            "camera_index": 0,
        }

        # Database & Logic
        self.db = Database()
        self.db.compact_old_data()  # Compact old data on startup
        self.analyzer = None
        self.reminder_manager = ReminderManager()
        self.is_tracking = False
        self.current_score = 100.0
        self.last_notification_time = 0
        self.notification_cooldown = 5.0
        self.bad_posture_start_time = 0
        self.posture_is_bad = False
        self.current_posture_issue = None
        self.last_reminder_time = time.time()
        self.is_flickering = False
        self.flicker_phase = False

        # Face-touch alert state
        self.face_touch_start_time = 0
        self.last_face_touch_notification_time = 0
        self.face_touch_grace = 0.5  # seconds of continuous touch before alert
        self.face_touch_cooldown = 10.0  # seconds between alerts

        self.score_buffer = []
        # Calculate maxlen based on fps: 10 seconds * fps
        self.rolling_buffer = deque(maxlen=self.settings["fps"] * 10)
        self.last_db_save_time = time.time()

        # UI Variables for modular frames
        self.sound_var = ctk.BooleanVar(value=self.settings["enable_sound"])
        self.bright_var = ctk.BooleanVar(value=self.settings["use_brightness"])
        self.low_annoyance_var = ctk.BooleanVar(value=self.settings["low_annoyance"])
        self.video_var = ctk.BooleanVar(value=self.settings["show_video"])
        self.reminder_var = ctk.BooleanVar(value=self.settings["reminders_enabled"])

        self.sidebar_visible = True
        self.setup_sidebar()
        self.init_main_area()

        # Tray Icon
        self.tray_icon = None
        self.setup_tray()

        # Start reminder loop
        self.check_reminders()

    def setup_sidebar(self):
        self.sidebar = Sidebar(self, controller=self)
        self.sidebar.pack(side="left", fill="y")

    def toggle_sidebar(self):
        self.sidebar.toggle_sidebar()

    def init_main_area(self):
        self.main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.main_frame.pack(
            side="right", fill="both", expand=True, padx=(10, 10), pady=30
        )

        self.feed_frame = FeedFrame(self.main_frame, self)
        self.dashboard_frame = DashboardFrame(self.main_frame, self)
        self.reminders_frame = RemindersFrame(self.main_frame, self)
        self.settings_frame = SettingsFrame(self.main_frame, self)
        self.about_frame = AboutFrame(self.main_frame)

        # Show initial frame
        self.show_feed()

    def show_feed(self):
        self.hide_all_frames()
        self.feed_frame.pack(fill="both", expand=True)
        self.sidebar.set_active_button(self.sidebar.nav_feed)

    def show_dashboard(self):
        self.hide_all_frames()
        self.dashboard_frame.pack(fill="both", expand=True)
        self.sidebar.set_active_button(self.sidebar.nav_dashboard)
        self.dashboard_frame.refresh_dashboard()

    def show_reminders(self):
        self.hide_all_frames()
        self.reminders_frame.pack(fill="both", expand=True)
        self.sidebar.set_active_button(self.sidebar.nav_reminders)

    def show_settings(self):
        self.hide_all_frames()
        self.settings_frame.pack(fill="both", expand=True)
        self.sidebar.set_active_button(self.sidebar.nav_settings)

    def show_about(self):
        self.hide_all_frames()
        self.about_frame.pack(fill="both", expand=True)
        self.sidebar.set_active_button(self.sidebar.nav_about)

    def hide_all_frames(self):
        self.feed_frame.pack_forget()
        self.dashboard_frame.pack_forget()
        self.reminders_frame.pack_forget()
        self.settings_frame.pack_forget()
        self.about_frame.pack_forget()

    def update_settings(self):
        was_sound_enabled = self.settings.get("enable_sound", False)
        self.settings["enable_sound"] = self.sound_var.get()

        if self.settings["enable_sound"] and not was_sound_enabled:
            send_notification("Shrimp Ripper", "Desktop alerts enabled", timeout=5)

        self.settings["use_brightness"] = self.bright_var.get()
        self.settings["low_annoyance"] = self.low_annoyance_var.get()
        self.settings["show_video"] = self.video_var.get()
        self.settings["reminders_enabled"] = self.reminder_var.get()
        # Update rolling buffer size if FPS changed
        if hasattr(self, "rolling_buffer"):
            new_maxlen = self.settings["fps"] * 10
            if self.rolling_buffer.maxlen != new_maxlen:
                self.rolling_buffer = deque(self.rolling_buffer, maxlen=new_maxlen)

    def calibrate_baseline(self, keep_camera_open: bool = False):
        """Calibrate posture and release the camera unless tracking will start."""
        if not self.analyzer:
            self.analyzer = PostureAnalyzer(camera_index=self.settings["camera_index"])
        if self.analyzer:
            # Disable button during calibration
            self.settings_frame.calibrate_button.configure(
                state="disabled", text="Calibrating..."
            )
            self.update()

            calibrating_analyzer = self.analyzer
            result, self.analyzer = calibrate_and_manage_camera(
                calibrating_analyzer, keep_camera_open
            )

            if result:
                # Update settings and UI
                self.settings_frame.calibrate_button.configure(
                    state="normal",
                    text="Calibrate ideal posture",
                    fg_color=COLORS["success"],
                )
                self.after(
                    2000,
                    lambda: self.settings_frame.calibrate_button.configure(
                        fg_color=COLORS["accent"]
                    ),
                )
            else:
                error = calibrating_analyzer.last_calibration_error
                self.settings_frame.calibrate_button.configure(
                    state="normal",
                    text=error or "Calibration failed - Try Again",
                    fg_color=COLORS["danger"],
                )
                self.after(
                    2000,
                    lambda: self.settings_frame.calibrate_button.configure(
                        fg_color=COLORS["accent"]
                    ),
                )
        else:
            self.settings_frame.calibrate_button.configure(
                state="normal",
                text="Camera Not Available",
                fg_color=COLORS["danger"],
            )
            self.after(
                2000,
                lambda: self.settings_frame.calibrate_button.configure(
                    fg_color=COLORS["accent"]
                ),
            )

    def toggle_tracking(self):
        if not self.is_tracking:
            # Auto-calibrate when starting
            self.calibrate_baseline(keep_camera_open=True)

            if self.analyzer:
                self.analyzer.set_fps(self.settings["fps"])
                self.is_tracking = True
                self.score_buffer = []
                self.rolling_buffer = deque(maxlen=self.settings["fps"] * 5)
                self.last_db_save_time = time.time()
                self.feed_frame.update_tracking_button(True)
                self.feed_frame.update_status("Tracking Active", COLORS["success_text"])
                self.update_video()
            else:
                self.feed_frame.update_status(
                    "Failed to start tracking: Camera not available",
                    COLORS["danger_text"],
                )
                self.feed_frame.update_tracking_button(False)
        else:
            self.is_tracking = False
            self.posture_is_bad = False
            self.current_posture_issue = None
            # Save remaining buffer
            if self.score_buffer:
                avg_score = sum(self.score_buffer) / len(self.score_buffer)
                self.db.save_score(avg_score)
                self.score_buffer = []

            if self.analyzer:
                self.analyzer.release()
                self.analyzer = None
            self.feed_frame.update_tracking_button(False)
            self.feed_frame.update_status("Tracking Stopped")
            self.feed_frame.update_video_feed(
                status_text="Camera feed not active",
                text_color=COLORS["text_secondary"],
            )

    def update_video(self):
        if not self.is_tracking or not self.analyzer:
            return

        result = self.analyzer.get_frame_data()
        if result:
            frame, data = result
            score = data.get("score")
            if score is not None:
                self.rolling_buffer.append(score)
                self.current_score = sum(self.rolling_buffer) / len(self.rolling_buffer)
                self.current_posture_issue = data.get("posture_issue")
                self.feed_frame.update_score(
                    self.current_score, self.settings["threshold"]
                )
                self.score_buffer.append(self.current_score)

            if time.time() - self.last_db_save_time >= 60:
                if self.score_buffer:
                    avg_score = sum(self.score_buffer) / len(self.score_buffer)
                    self.db.save_score(avg_score)

                    # Gamification: Award XP for good minutes
                    if avg_score >= self.settings["threshold"]:
                        self.handle_xp_gain(1)

                    self.score_buffer = []
                self.last_db_save_time = time.time()

            # Use hysteresis so borderline readings do not flicker between states.
            if score is not None:
                self.posture_is_bad = update_bad_posture_state(
                    self.current_score,
                    self.settings["threshold"],
                    self.posture_is_bad,
                )
            else:
                self.posture_is_bad = False
                self.bad_posture_start_time = 0

            if self.posture_is_bad:
                if self.bad_posture_start_time == 0:
                    self.bad_posture_start_time = time.time()
                if (
                    time.time() - self.bad_posture_start_time
                    >= self.settings["grace_period"]
                ):
                    self.notify_user()
            elif score is not None:
                self.bad_posture_start_time = 0

            if data.get("in_rest_mode"):
                self.feed_frame.update_status(
                    "Rest mode — no score recorded", COLORS["text_secondary"]
                )
            elif self.posture_is_bad:
                issue = ISSUE_LABELS.get(
                    self.current_posture_issue, "Bad posture detected"
                )
                self.feed_frame.update_status(issue, COLORS["danger_text"])
            else:
                self.feed_frame.update_status("Tracking Active", COLORS["success_text"])

            # Check for face touching
            if data.get("face_touching"):
                if self.face_touch_start_time == 0:
                    self.face_touch_start_time = time.time()
                if time.time() - self.face_touch_start_time >= self.face_touch_grace:
                    self.notify_face_touch(data.get("face_touch_hand"))
            else:
                self.face_touch_start_time = 0

            # Determine if we should be flickering (Low Annoyance Mode)
            should_flicker = False
            if self.low_annoyance_var.get():
                if self.posture_is_bad and (
                    time.time() - self.bad_posture_start_time
                    >= self.settings["grace_period"]
                ):
                    should_flicker = True
                if data.get("face_touching") and (
                    time.time() - self.face_touch_start_time >= self.face_touch_grace
                ):
                    should_flicker = True
            self.is_flickering = should_flicker
            self.update_tray_icon()

            if self.settings["show_video"]:
                self.feed_frame.update_video_feed(frame=frame)
            else:
                # Prioritize messaging: face-touch > bad posture > normal
                status_text = "Tracking Active (Video Hidden)"
                text_color = COLORS["accent"]
                if data.get("in_rest_mode"):
                    status_text = "Rest mode — no posture score recorded"
                    text_color = COLORS["text_secondary"]
                elif data.get("face_touching"):
                    status_text = "⚠️ FACE TOUCH DETECTED ⚠️"
                    text_color = COLORS["danger_text"]
                elif self.posture_is_bad:
                    issue = ISSUE_LABELS.get(
                        self.current_posture_issue, "Bad posture detected"
                    )
                    status_text = f"⚠️ {issue.upper()} ⚠️"
                    text_color = COLORS["danger_text"]
                self.feed_frame.update_video_feed(
                    status_text=status_text, text_color=text_color
                )

            self.after(int(1000 / self.settings["fps"]), self.update_video)
        else:
            self.after(100, self.update_video)

    def notify_user(self):
        current_time = time.time()
        if current_time - self.last_notification_time < self.notification_cooldown:
            return

        self.last_notification_time = current_time
        self.db.save_warning()

        if self.sound_var.get() and not self.low_annoyance_var.get():
            issue = ISSUE_LABELS.get(
                self.current_posture_issue, "Your posture is slipping"
            )
            send_notification(
                "Posture Alert",
                f"{issue}. Adjust your position and sit comfortably upright.",
                timeout=20,
            )

        if self.bright_var.get():
            # Visual alert: flash the window background
            self.configure(fg_color=COLORS["danger"])
            self.after(500, lambda: self.configure(fg_color=COLORS["bg"]))

    def notify_face_touch(self, which_hand=None):
        """Alert the user when a hand is touching the face."""
        current_time = time.time()
        if (
            current_time - self.last_face_touch_notification_time
            < self.face_touch_cooldown
        ):
            return
        self.last_face_touch_notification_time = current_time

        hand_txt = f" ({which_hand} hand)" if which_hand else ""

        if self.sound_var.get() and not self.low_annoyance_var.get():
            send_notification(
                "Face Touch Alert",
                f"Try to avoid touching your face{hand_txt}.",
                timeout=15,
            )

        if self.bright_var.get():
            # Brief flash in warning color
            self.configure(fg_color=COLORS["danger"])
            self.after(300, lambda: self.configure(fg_color=COLORS["bg"]))

    def check_reminders(self):
        if self.settings["reminders_enabled"]:
            current_time = time.time()
            elapsed_minutes = (current_time - self.last_reminder_time) / 60

            if elapsed_minutes >= self.settings["reminder_interval"]:
                self.trigger_reminder()
                self.last_reminder_time = current_time

        # Update RemindersFrame countdown if it's the current frame
        if hasattr(self, "reminders_frame") and self.reminders_frame.winfo_manager():
            self.reminders_frame.update_countdown()

        # Check every 1 second for smoother countdown
        self.after(1000, self.check_reminders)

    def trigger_reminder(self):
        message = self.reminder_manager.get_random_reminder()
        send_notification("Shrimp Ripper Reminder", message, timeout=15)

    def on_closing(self):
        if self.analyzer:
            self.analyzer.release()
        self.db.close()
        if self.tray_icon:
            self.tray_icon.stop()
        self.destroy()

    def setup_tray(self):
        """Initializes the system tray icon with a context menu."""
        if not supports_legacy_system_tray():
            return

        self.tray_menu = pystray.Menu(
            item("Shrimp Ripper Overview", self.show_overview_from_tray),
            pystray.Menu.SEPARATOR,
            item(self.get_tracking_text, self.toggle_tracking_from_tray),
            item("Open App", self.show_app_from_tray, default=True),
            pystray.Menu.SEPARATOR,
            item("Quit", self.quit_from_tray),
        )

        # Create initial icon with score 100
        image = self.create_tray_icon_image(100)
        # Use a more standard name and title for better compatibility
        self.tray_icon = pystray.Icon(
            "shrimp_ripper", image, title="Shrimp Ripper", menu=self.tray_menu
        )

        # Run tray icon in a separate thread
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def get_tracking_text(self, item):
        """Returns the appropriate text for the tracking toggle menu item."""
        return "Stop Tracking" if self.is_tracking else "Start Tracking"

    def toggle_tracking_from_tray(self, icon, item):
        """Thread-safe call to toggle tracking from tray menu."""
        self.after(0, self.toggle_tracking)

    def show_app_from_tray(self, icon, item):
        """Thread-safe call to show app from tray menu."""
        self.after(0, self.ensure_visible)

    def show_overview_from_tray(self, icon, item):
        """Thread-safe call to show overview from tray."""
        self.after(0, self.display_overview_notification)

    def quit_from_tray(self, icon, item):
        """Thread-safe call to quit from tray menu."""
        self.after(0, self.on_closing)

    def ensure_visible(self):
        """Robustly brings the main window to front."""
        if self.state() == "iconic" or not self.winfo_viewable():
            self.deiconify()
        self.lift()
        self.focus_force()

    def display_overview_notification(self):
        """Displays a notification with current status and basic functionality overview."""
        status = "Active" if self.is_tracking else "Stopped"
        msg = (
            f"Shrimp Ripper is {status}.\n"
            f"Current Posture Score: {int(self.current_score)}%\n\n"
            "- Start/Stop tracking via tray menu.\n"
            "- Maintain high score to avoid alerts.\n"
            "- Click Open App to see your dashboard."
        )
        send_notification("Shrimp Ripper Overview", msg, timeout=8)

    def create_tray_icon_image(self, score, highlight=False):
        """Generates a dynamic icon image with the current score and a circle diagram."""
        width = 64
        height = 64
        # Use transparent background
        image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        dc = ImageDraw.Draw(image)

        threshold = self.settings["threshold"]
        color = COLORS["success_text"] if score >= threshold else COLORS["danger_text"]

        if highlight:
            dc.ellipse(
                [2, 2, width - 2, height - 2],
                fill=COLORS["danger"] if score < threshold else COLORS["warning"],
            )

        margin = 4
        # Draw background gray circle for the full track
        dc.ellipse(
            [margin, margin, width - margin, height - margin],
            outline="#E5E7EB",
            width=6,
        )

        # Draw progress arc
        # In Pillow, start=0 is at 3 o'clock, we want 12 o'clock, so start=-90
        start_angle = -90
        extent = (score / 100.0) * 360
        dc.arc(
            [margin, margin, width - margin, height - margin],
            start=start_angle,
            end=start_angle + extent,
            fill=color,
            width=6,
        )

        # Load a font
        try:
            font_path = get_resource_path("shrimp_ripper/fonts/DejaVuSans-Bold.ttf")
            font = ImageFont.truetype(font_path, 28)
        except Exception:
            try:
                font_path = get_resource_path("shrimp_ripper/fonts/arialbd.ttf")
                font = ImageFont.truetype(font_path, 28)
            except Exception:
                font = ImageFont.load_default()

        # Draw score text
        text = str(int(score))
        # Use textbbox for accurate text measurement, falling back to older method if necessary
        # The LSP error "Cannot access attribute "textsize" for class "ImageDraw"" suggests
        # textsize is deprecated or removed. Rely on textbbox.
        bbox = dc.textbbox((0, 0), text, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]

        dc.text(((width - w) / 2, (height - h) / 2 - 2), text, font=font, fill=color)

        return image

    def update_tray_icon(self):
        """Updates the tray icon image with the current score."""
        if self.tray_icon:
            if self.is_flickering:
                self.flicker_phase = not self.flicker_phase
                self.tray_icon.icon = self.create_tray_icon_image(
                    self.current_score, highlight=self.flicker_phase
                )
            else:
                self.flicker_phase = False
                self.tray_icon.icon = self.create_tray_icon_image(self.current_score)

    def toggle_window(self):
        """Toggles the main window visibility."""
        if self.state() == "iconic" or not self.winfo_viewable():
            self.deiconify()
            self.lift()
            self.focus_force()
        else:
            self.withdraw()

    def handle_xp_gain(self, xp_gain):
        """Handles XP gain and potential level-ups."""
        stats = self.db.get_stats(threshold=self.settings["threshold"])
        current_xp = stats["xp"]
        current_level = stats["level"]

        new_xp = current_xp + xp_gain
        new_level = current_level

        # Check for level up
        levels = GAMIFICATION["levels"]
        for lv_info in levels:
            if new_xp >= lv_info["xp"]:
                new_level = lv_info["level"]

        if new_level > current_level:
            # Level Up!
            lv_data = next(l for l in levels if l["level"] == new_level)
            msg = f"Level Up! You are now a {lv_data['title']} {lv_data['emoji']}"
            send_notification("Shrimp Ripper Evolution", msg, timeout=10)
            self.db.update_gamification(xp_gain, new_level=new_level)
        else:
            self.db.update_gamification(xp_gain)


if __name__ == "__main__":
    app = ShrimpRipperApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
