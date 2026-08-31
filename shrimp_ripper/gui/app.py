import os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"  # Suppress TF logs
os.environ["GLOG_minloglevel"] = "3"  # Suppress Google logging
os.environ["OPENCV_LOG_LEVEL"] = "OFF"  # Suppress OpenCV logging

if "GI_TYPELIB_PATH" not in os.environ:
    _system_typelib = "/usr/lib/x86_64-linux-gnu/girepository-1.0"
    if os.path.isdir(_system_typelib):
        os.environ["GI_TYPELIB_PATH"] = _system_typelib

import logging
import sys
import time
import threading
from collections import deque
from PIL import Image, ImageDraw, ImageFont, ImageTk
import pystray
from pystray import MenuItem as item

import customtkinter as ctk
import tkinter as tk
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# customtkinter draws rounded corners, circles, and checkmarks on Linux by
# rendering text through a bundled custom font that it installs by copying
# into ~/.fonts at import time. Tk's own font lookup doesn't reliably pick
# that font up in every environment (fontconfig sees it, Tk doesn't), and
# when it fails every one of those shapes silently falls back to Tk's
# built-in 'fixed' bitmap font instead - which is how a checkmark ends up
# rendering as a literal letter. Polygon-based drawing (what customtkinter
# already uses on macOS) draws real vector shapes instead, so it has no
# dependency on that font being resolvable at all.
if not sys.platform.startswith("win"):
    ctk.DrawEngine.preferred_drawing_method = "polygon_shapes"

from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer
from shrimp_ripper.computer_vision.posture_scoring import (
    ISSUE_LABELS,
    calculate_reward_volume,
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
from shrimp_ripper.gui.tray_support import supports_system_tray
from shrimp_ripper.notifications import send_notification
from shrimp_ripper.sounds import play_posture_tone
from shrimp_ripper.utils import get_resource_path

LOGGER = logging.getLogger(__name__)


class ShrimpRipperApp(ctk.CTk):
    def __init__(self):
        super().__init__(className="ShrimpRipper")
        self.title("Shrimp Ripper")
        # Set window geometry and constraints
        self.geometry("1100x700")
        self.minsize(900, 620)
        ctk.set_appearance_mode("light")

        try:
            icon_path = get_resource_path("shrimp_ripper/gui/icon.png")
            if os.path.exists(icon_path):
                self._icon_photo = tk.PhotoImage(file=icon_path)
                self.iconphoto(True, self._icon_photo)
        except Exception:
            pass

        self.font_family = FONT_FAMILY
        self.configure(fg_color=COLORS["bg"])

        # Settings
        self.settings = {
            "enable_sound": True,
            "use_brightness": False,
            "low_annoyance": False,
            "auditory_mode": False,
            "auditory_volume": 0.8,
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

        # Restore persisted settings over the defaults above. Only known keys
        # are applied, so settings removed in a later version are ignored
        # instead of leaking back in from an old save.
        saved_settings = self.db.load_settings()
        for key, value in saved_settings.items():
            if key in self.settings:
                self.settings[key] = value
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
        self._last_tone_time = 0.0
        self._last_reward_tone_time = 0.0
        self._last_reward_score = None
        self.session_lowest_score = 100.0

        # Face-touch alert state
        self.face_touch_start_time = 0
        self.last_face_touch_notification_time = 0
        self.face_touch_grace = 0.5  # seconds of continuous touch before alert
        self.face_touch_cooldown = 10.0  # seconds between alerts

        self.score_buffer = []
        # Calculate maxlen based on fps: 10 seconds * fps
        self.rolling_buffer = deque(maxlen=self.settings["fps"] * 10)
        self.last_db_save_time = time.time()
        self._current_tk_icon = None
        self._last_icon_score = -1
        self._last_tray_update = 0.0
        self._score_popup = None
        self._loading_label = None
        self._active_tab = "feed"
        self._last_dashboard_refresh = 0
        self._calibration_animation_job = None
        self._calibration_animation_frame = 0
        self._calibrating = False
        self._spinner_frames = None

        # UI Variables for modular frames
        self.sound_var = ctk.BooleanVar(value=self.settings["enable_sound"])
        self.bright_var = ctk.BooleanVar(value=self.settings["use_brightness"])
        self.low_annoyance_var = ctk.BooleanVar(value=self.settings["low_annoyance"])
        self.auditory_mode_var = ctk.BooleanVar(value=self.settings["auditory_mode"])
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

        # Building customtkinter's scrollable frames (dashboard, reminders,
        # settings) is expensive - each widget added triggers a synchronous
        # scrollbar redraw. Only the feed frame is needed to show the initial
        # view; the rest are built lazily on first visit so the window
        # becomes interactive immediately instead of freezing at startup.
        self.feed_frame = FeedFrame(self.main_frame, self)
        self.dashboard_frame = None
        self.reminders_frame = None
        self.settings_frame = None
        self.about_frame = None

        # Show initial frame
        self.show_feed()

    def _ensure_dashboard_frame(self):
        if self.dashboard_frame is None:
            self.dashboard_frame = DashboardFrame(self.main_frame, self)
        return self.dashboard_frame

    def _ensure_reminders_frame(self):
        if self.reminders_frame is None:
            self.reminders_frame = RemindersFrame(self.main_frame, self)
        return self.reminders_frame

    def _ensure_settings_frame(self):
        if self.settings_frame is None:
            self.settings_frame = SettingsFrame(self.main_frame, self)
        return self.settings_frame

    def _ensure_about_frame(self):
        if self.about_frame is None:
            self.about_frame = AboutFrame(self.main_frame)
        return self.about_frame

    def show_feed(self):
        self.hide_all_frames()
        self._active_tab = "feed"
        self.feed_frame.pack(fill="both", expand=True)
        self.sidebar.set_active_button(self.sidebar.nav_feed)

    def show_dashboard(self):
        self.hide_all_frames()
        self._active_tab = "dashboard"
        self.sidebar.set_active_button(self.sidebar.nav_dashboard)

        if self.dashboard_frame is not None:
            self.dashboard_frame.pack(fill="both", expand=True)
            # Building the charts is expensive; skip re-drawing them on a
            # quick tab bounce and only refresh once the data could plausibly
            # have changed.
            if time.time() - self._last_dashboard_refresh >= 5:
                self.dashboard_frame.refresh_dashboard()
                self._last_dashboard_refresh = time.time()
            return

        # First visit: building this frame's charts is slow (customtkinter's
        # widget rendering plus matplotlib canvas setup). Show a placeholder
        # immediately and defer the build a tick so it actually paints before
        # the heavy, blocking construction starts - otherwise the window
        # looks frozen for the whole build instead of showing it's working.
        self._show_loading_placeholder()
        self.after(10, self._finish_show_dashboard)

    def _finish_show_dashboard(self):
        if self._active_tab != "dashboard":
            return
        self._ensure_dashboard_frame()
        self._hide_loading_placeholder()
        self.dashboard_frame.pack(fill="both", expand=True)
        self.dashboard_frame.refresh_dashboard()
        self._last_dashboard_refresh = time.time()

    def show_reminders(self):
        self.hide_all_frames()
        self._active_tab = "reminders"
        self.sidebar.set_active_button(self.sidebar.nav_reminders)

        if self.reminders_frame is not None:
            self.reminders_frame.pack(fill="both", expand=True)
            return

        self._show_loading_placeholder()
        self.after(10, self._finish_show_reminders)

    def _finish_show_reminders(self):
        if self._active_tab != "reminders":
            return
        self._ensure_reminders_frame()
        self._hide_loading_placeholder()
        self.reminders_frame.pack(fill="both", expand=True)

    def show_settings(self):
        self.hide_all_frames()
        self._active_tab = "settings"
        self.sidebar.set_active_button(self.sidebar.nav_settings)

        if self.settings_frame is not None:
            self.settings_frame.pack(fill="both", expand=True)
            return

        self._show_loading_placeholder()
        self.after(10, self._finish_show_settings)

    def _finish_show_settings(self):
        if self._active_tab != "settings":
            return
        self._ensure_settings_frame()
        self._hide_loading_placeholder()
        self.settings_frame.pack(fill="both", expand=True)

    def show_about(self):
        self.hide_all_frames()
        self._active_tab = "about"
        self._ensure_about_frame()
        self.about_frame.pack(fill="both", expand=True)
        self.sidebar.set_active_button(self.sidebar.nav_about)

    def _show_loading_placeholder(self):
        self._loading_label = ctk.CTkLabel(
            self.main_frame,
            text="Loading…",
            font=ctk.CTkFont(family=self.font_family, size=16),
            text_color=COLORS["text_secondary"],
        )
        self._loading_label.pack(fill="both", expand=True)

    def _hide_loading_placeholder(self):
        if self._loading_label is not None:
            self._loading_label.destroy()
            self._loading_label = None

    def hide_all_frames(self):
        self.feed_frame.pack_forget()
        if self.dashboard_frame is not None:
            self.dashboard_frame.pack_forget()
        if self.reminders_frame is not None:
            self.reminders_frame.pack_forget()
        if self.settings_frame is not None:
            self.settings_frame.pack_forget()
        if self.about_frame is not None:
            self.about_frame.pack_forget()
        self._hide_loading_placeholder()

    def update_settings(self):
        was_sound_enabled = self.settings.get("enable_sound", False)
        self.settings["enable_sound"] = self.sound_var.get()

        if self.settings["enable_sound"] and not was_sound_enabled:
            send_notification("Shrimp Ripper", "Desktop alerts enabled", timeout=5)

        self.settings["use_brightness"] = self.bright_var.get()
        self.settings["low_annoyance"] = self.low_annoyance_var.get()
        self.settings["auditory_mode"] = self.auditory_mode_var.get()
        self.settings["show_video"] = self.video_var.get()
        self.settings["reminders_enabled"] = self.reminder_var.get()
        # Update rolling buffer size if FPS changed
        if hasattr(self, "rolling_buffer"):
            new_maxlen = self.settings["fps"] * 10
            if self.rolling_buffer.maxlen != new_maxlen:
                self.rolling_buffer = deque(self.rolling_buffer, maxlen=new_maxlen)

        self.persist_settings()

    def persist_settings(self):
        """Saves the current settings dict so it survives app restarts."""
        self.db.save_settings(self.settings)

    def calibrate_baseline(self, keep_camera_open: bool = False, on_complete=None):
        """Calibrate posture in a background thread so the UI stays responsive.

        Opening the camera and loading the posture model can take a few
        seconds; running it off the main thread keeps the window (and any
        loading animation) responsive instead of freezing until it's done.

        on_complete, if given, is called on the main thread once calibration
        finishes, success or failure.
        """
        if self._calibrating:
            # Calibration no longer blocks the UI, so guard against a second
            # calibration (e.g. via the Settings button) overlapping with one
            # already running in the background and racing over the camera.
            # Still call on_complete so a caller waiting on it (e.g. the
            # tracking-start animation) doesn't get stuck forever.
            if on_complete:
                on_complete()
            return
        self._calibrating = True

        if self.settings_frame is not None:
            self.settings_frame.calibrate_button.configure(
                state="disabled", text="Calibrating..."
            )

        existing_analyzer = self.analyzer
        camera_index = self.settings["camera_index"]

        def worker():
            analyzer = existing_analyzer
            result, retained_analyzer = None, None
            try:
                if not analyzer:
                    analyzer = PostureAnalyzer(camera_index=camera_index)
                result, retained_analyzer = calibrate_and_manage_camera(
                    analyzer, keep_camera_open
                )
            except Exception:
                # An unexpected camera/model failure here must still reach
                # the main thread - otherwise the UI (button, animation)
                # waiting on on_complete would be stuck disabled forever.
                LOGGER.exception("Calibration failed unexpectedly")
            self.after(
                0,
                lambda: self._finish_calibrate_baseline(
                    analyzer, result, retained_analyzer, on_complete
                ),
            )

        threading.Thread(target=worker, daemon=True).start()

    def _finish_calibrate_baseline(
        self, calibrating_analyzer, result, retained_analyzer, on_complete
    ):
        self._calibrating = False
        self.analyzer = retained_analyzer

        if self.settings_frame is not None:
            if result:
                self.settings_frame.calibrate_button.configure(
                    state="normal",
                    text="Calibrate ideal posture",
                    fg_color=COLORS["success"],
                )
            else:
                error = (
                    calibrating_analyzer.last_calibration_error
                    if calibrating_analyzer is not None
                    else ""
                )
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

        if on_complete:
            on_complete()

    def _load_spinner_frames(self):
        """Loads (and caches) the rotating shrimp spinner shown while
        starting tracking, one frame per 30 degrees of rotation."""
        if self._spinner_frames is None:
            frames = []
            for i in range(12):
                path = get_resource_path(f"shrimp_ripper/gui/icons/spinner/frame_{i}.png")
                image = Image.open(path)
                frames.append(
                    ctk.CTkImage(light_image=image, dark_image=image, size=(80, 80))
                )
            self._spinner_frames = frames
        return self._spinner_frames

    def _start_calibration_animation(self):
        self._calibration_animation_frame = 0
        self._tick_calibration_animation()

    def _tick_calibration_animation(self):
        frames = self._load_spinner_frames()
        frame = frames[self._calibration_animation_frame % len(frames)]
        self._calibration_animation_frame += 1
        self.feed_frame.show_loading_image(frame)
        self._calibration_animation_job = self.after(
            80, self._tick_calibration_animation
        )

    def _stop_calibration_animation(self):
        if self._calibration_animation_job is not None:
            self.after_cancel(self._calibration_animation_job)
            self._calibration_animation_job = None

    def toggle_tracking(self):
        if not self.is_tracking:
            self.feed_frame.track_button.configure(state="disabled", text="Starting...")
            self.feed_frame.update_status("Starting camera...", COLORS["text_secondary"])
            self._start_calibration_animation()
            self.calibrate_baseline(
                keep_camera_open=True, on_complete=self._finish_start_tracking
            )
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
            self.update_tray_icon()

    def _finish_start_tracking(self):
        self._stop_calibration_animation()
        self.feed_frame.track_button.configure(state="normal")
        # Clear the spinner immediately rather than leaving it on screen
        # until update_video()'s first tick replaces it - that tick can
        # come back empty (camera not ready yet) and leave it frozen there.
        self.feed_frame.update_video_feed(
            status_text="Tracking Active", text_color=COLORS["text_secondary"]
        )

        if self.analyzer:
            self.analyzer.set_fps(self.settings["fps"])
            self.is_tracking = True
            self.score_buffer = []
            self.rolling_buffer = deque(maxlen=self.settings["fps"] * 5)
            self.last_db_save_time = time.time()
            self.session_lowest_score = 100.0
            self._last_reward_score = None
            self.feed_frame.update_tracking_button(True)
            self.feed_frame.update_status("Tracking Active", COLORS["success_text"])
            self.update_video()
        else:
            self.feed_frame.update_video_feed(
                status_text="Camera feed not active",
                text_color=COLORS["text_secondary"],
            )
            self.feed_frame.update_status(
                "Failed to start tracking: Camera not available",
                COLORS["danger_text"],
            )
            self.feed_frame.update_tracking_button(False)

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
                self.session_lowest_score = min(
                    self.session_lowest_score, self.current_score
                )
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
                    # A fresh touch should never be swallowed by the cooldown
                    # left over from an earlier, separate touch.
                    self.last_face_touch_notification_time = 0
                if time.time() - self.face_touch_start_time >= self.face_touch_grace:
                    self.notify_face_touch(data.get("face_touch_hand"))
            else:
                self.face_touch_start_time = 0

            if self.auditory_mode_var.get() and score is not None:
                base_volume = self.settings.get("auditory_volume", 0.8)
                played_reward = False

                # Reward tone: whenever the score climbs back up from a dip,
                # rewarding the user for improving. Quiet right after
                # climbing out of a deep dip, swelling louder as the score
                # closes back in on baseline. Gated on an actual bad-posture
                # dip this session (not just normal score jitter) and a
                # meaningful uptick, otherwise ordinary rolling-average noise
                # around a decent score triggers it on almost every frame.
                if (
                    self._last_reward_score is not None
                    and self.current_score - self._last_reward_score >= 1.0
                    and self.session_lowest_score < self.settings["threshold"]
                    and time.time() - self._last_reward_tone_time >= 2.0
                ):
                    reward_volume = calculate_reward_volume(
                        self.current_score,
                        self.session_lowest_score,
                        max_volume=base_volume,
                    )
                    if reward_volume > 0:
                        self._last_reward_tone_time = time.time()
                        play_posture_tone(reward_volume)
                        played_reward = True

                self._last_reward_score = self.current_score

                # Alert tone: gentle tone as soon as posture goes bad, no wait
                # for the notification grace period. Skipped this frame if a
                # reward tone already played, so the two don't overlap.
                if (
                    not played_reward
                    and self.posture_is_bad
                    and time.time() - self._last_tone_time >= 2.0
                ):
                    self._last_tone_time = time.time()
                    play_posture_tone(base_volume)

            # Determine if we should be flickering (Low Annoyance Mode). This
            # is the visual stand-in for the desktop notification that
            # low-annoyance mode suppresses, so - like the auditory tone -
            # it shouldn't sit behind the same long notification grace
            # period; it should flicker as soon as posture actually goes bad.
            should_flicker = False
            if self.low_annoyance_var.get():
                if self.posture_is_bad:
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
        if self.reminders_frame is not None and self.reminders_frame.winfo_manager():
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
        if not supports_system_tray(pystray.Icon.__module__):
            return

        self.tray_menu = pystray.Menu(
            item("Shrimp Ripper Overview", self.show_overview_from_tray),
            item("Show Score Graph", self.show_score_graph_from_tray, default=True),
            pystray.Menu.SEPARATOR,
            item(self.get_tracking_text, self.toggle_tracking_from_tray),
            item("Open App", self.show_app_from_tray),
            pystray.Menu.SEPARATOR,
            item("Quit", self.quit_from_tray),
        )

        # Create initial icon with score 100
        image = self.create_tray_icon_image(100)
        # Use a more standard name and title for better compatibility
        self.tray_icon = pystray.Icon(
            "ShrimpRipper", image, title="Shrimp Ripper", menu=self.tray_menu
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

    def show_score_graph_from_tray(self, icon, item):
        """Thread-safe call to show the score graph popup from tray."""
        self.after(0, self.show_score_graph_popup)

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

    def show_score_graph_popup(self):
        """Opens (or refreshes/refocuses) a small popup graphing recent scores."""
        if self._score_popup is not None and self._score_popup.winfo_exists():
            self._refresh_score_popup()
            self._score_popup.deiconify()
            self._score_popup.lift()
            self._score_popup.focus_force()
            return

        popup = ctk.CTkToplevel(self)
        popup.title("Shrimp Ripper — Score")
        popup.geometry("360x240")
        popup.resizable(False, False)
        popup.configure(fg_color=COLORS["bg"])
        popup.attributes("-topmost", True)
        popup.protocol("WM_DELETE_WINDOW", popup.destroy)
        self._score_popup = popup

        fig = Figure(figsize=(3.4, 1.9), dpi=100, facecolor=COLORS["bg"])
        ax = fig.add_subplot(111)
        canvas = FigureCanvasTkAgg(fig, master=popup)
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)
        self._score_popup_fig = fig
        self._score_popup_ax = ax
        self._score_popup_canvas = canvas

        self._refresh_score_popup()

    def _refresh_score_popup(self):
        ax = self._score_popup_ax
        ax.clear()

        scores = self.db.get_scores(limit=30, interval="minute")
        scores.reverse()
        values = [row[1] for row in scores]

        if values:
            ax.plot(values, color=COLORS["accent"], linewidth=2)
            ax.fill_between(
                range(len(values)), values, color=COLORS["accent"], alpha=0.15
            )
            ax.axhline(
                self.settings["threshold"],
                color=COLORS["danger_text"],
                linestyle="--",
                linewidth=1,
            )
        else:
            ax.text(
                0.5,
                0.5,
                "No data yet",
                ha="center",
                va="center",
                transform=ax.transAxes,
                color=COLORS["text_secondary"],
            )

        ax.set_ylim(0, 100)
        ax.set_xticks([])
        ax.set_facecolor(COLORS["card_bg"])
        ax.set_title(
            f"Current score: {int(self.current_score)}%",
            fontsize=10,
            color=COLORS["text_body"],
        )
        self._score_popup_fig.tight_layout()
        self._score_popup_canvas.draw()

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
            font = ImageFont.truetype(font_path, 22)
        except Exception:
            try:
                font_path = get_resource_path("shrimp_ripper/fonts/arialbd.ttf")
                font = ImageFont.truetype(font_path, 22)
            except Exception:
                font = ImageFont.load_default()

        # Draw score text
        text = f"{int(score)}%"
        # Use textbbox for accurate text measurement
        bbox = dc.textbbox((0, 0), text, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]

        dc.text(((width - w) / 2, (height - h) / 2 - 2), text, font=font, fill=color)

        return image

    def update_tray_icon(self):
        """Updates the tray icon and taskbar icon with the current score."""
        score_int = int(self.current_score)
        score_text = f"{score_int}%"

        # Only update if the score changed or if we are flickering
        if self._last_icon_score != score_int or self.is_flickering:
            # pystray's GTK/AppIndicator backend writes a fresh temp PNG and
            # reloads it through the icon theme on every set_icon() call.
            # While flickering, update_video() calls this once per video
            # frame (5+/sec) - faster than the panel host can keep up with,
            # which spams "gtk_widget_get_scale_factor: assertion
            # 'GTK_IS_WIDGET' failed" GTK-CRITICAL warnings. Throttling to a
            # steady ~2.5Hz still reads as a flicker but stays well within
            # what the panel can actually redraw.
            now = time.time()
            if now - self._last_tray_update < 0.4:
                return
            self._last_tray_update = now

            self._last_icon_score = score_int

            if self.tray_icon:
                if self.is_flickering:
                    self.flicker_phase = not self.flicker_phase
                    icon_img = self.create_tray_icon_image(
                        self.current_score, highlight=self.flicker_phase
                    )
                else:
                    self.flicker_phase = False
                    icon_img = self.create_tray_icon_image(self.current_score)
                
                self.tray_icon.title = f"Shrimp Ripper: {score_text}"
                self.tray_icon.icon = icon_img
            else:
                icon_img = self.create_tray_icon_image(self.current_score)
            
            # Also update window icon (taskbar)
            try:
                self._current_tk_icon = ImageTk.PhotoImage(icon_img)
                self.iconphoto(True, self._current_tk_icon)
                # Update window title to show percentage too
                self.title(f"Shrimp Ripper ({score_text})")
            except Exception:
                pass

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
