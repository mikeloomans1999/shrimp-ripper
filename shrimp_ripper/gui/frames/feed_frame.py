import tkinter as tk

import customtkinter as ctk
import cv2
from PIL import Image
from shrimp_ripper.gui.constants import COLORS, FONT_FAMILY


class FeedFrame(ctk.CTkFrame):
    def __init__(self, master, controller, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.controller = controller

        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 15))

        title = ctk.CTkLabel(
            header_frame,
            text="Active Feed",
            font=ctk.CTkFont(family=FONT_FAMILY, size=28, weight="bold"),
            text_color=COLORS["text_body"],
        )
        title.pack(side="left")

        score_container = ctk.CTkFrame(
            header_frame,
            fg_color=COLORS["card_bg"],
            corner_radius=25,
            border_width=1,
            border_color=COLORS["border"],
            width=130,
            height=45,
        )
        score_container.pack(side="right")
        score_container.pack_propagate(False)

        self.score_label = ctk.CTkLabel(
            score_container,
            text=f"{self.controller.current_score:.0f}%",
            font=ctk.CTkFont(family=FONT_FAMILY, size=18, weight="bold"),
            text_color=COLORS["success_text"],
        )
        self.score_label.pack(expand=True)

        controls_frame = ctk.CTkFrame(self, fg_color="transparent")
        controls_frame.pack(fill="x", pady=(0, 15))

        self.track_button = ctk.CTkButton(
            controls_frame,
            text="Start Tracking",
            command=self.controller.toggle_tracking,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            height=48,
            corner_radius=12,
            width=180,
            border_spacing=2,
        )
        self.track_button.pack(side="left", padx=(0, 20))

        self.video_checkbox = ctk.CTkSwitch(
            controls_frame,
            text="Show Camera Feed",
            variable=self.controller.video_var,
            command=self.controller.update_settings,
            font=ctk.CTkFont(family=FONT_FAMILY, size=14),
            fg_color="#FFFFFF",
            progress_color=COLORS["accent"],
            border_width=1,
            border_color=COLORS["border"],
            button_hover_color=COLORS["accent_hover"],
            text_color=COLORS["text_body"],
        )
        self.video_checkbox.pack(side="left", padx=10)

        self.status_text = ctk.CTkLabel(
            controls_frame,
            text="Ready",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
            text_color=COLORS["text_secondary"],
        )
        self.status_text.pack(side="left", padx=15)

        self.video_container = ctk.CTkFrame(
            self,
            fg_color="#111827",
            corner_radius=16,
            border_width=1,
            border_color="#1F2937",
        )
        self.video_container.pack(expand=True, fill="both")

        self.video_label = ctk.CTkLabel(
            self.video_container,
            text="Camera feed not active",
            font=ctk.CTkFont(family=FONT_FAMILY, size=16),
            text_color="#6B7280",
            fg_color="transparent",
        )
        self.video_label.pack(expand=True, fill="both")

    def update_score(self, score, threshold):
        self.score_label.configure(text=f"{score:.0f}%")
        if score >= threshold:
            color = COLORS["success_text"]
        elif score >= threshold * 0.8:
            color = COLORS["warning_text"]
        else:
            color = COLORS["danger_text"]
        self.score_label.configure(text_color=color)

    def update_video_feed(self, frame=None, status_text=None, text_color=None):
        if frame is not None:
            cv2image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
            img = Image.fromarray(cv2image)
            imgtk = ctk.CTkImage(light_image=img, dark_image=img, size=(640, 480))
            try:
                self.video_label.configure(image=imgtk, text="")
                self.video_label.image = imgtk
            except (ModuleNotFoundError, tk.TclError):
                # Keep tracking functional if a future package omits Pillow's
                # optional Tk bridge; the PyInstaller spec includes it explicitly.
                self.controller.video_var.set(False)
                self.controller.settings["show_video"] = False
                self._clear_video_image()
                self.video_label.configure(
                    text="Camera preview unavailable",
                    text_color=COLORS["danger_text"],
                )
        else:
            self._clear_video_image()
            self.video_label.configure(text=status_text, text_color=text_color)

    def _clear_video_image(self):
        # CTkLabel.configure(image=None) is a no-op in customtkinter - its
        # internal _update_image() only pushes a new image to the underlying
        # tkinter.Label, never clears one. Without reaching into the wrapped
        # label directly, the last image set (spinner frame or camera frame)
        # stays frozen on screen even after switching to text-only status.
        self.video_label.configure(image=None)
        self.video_label._label.configure(image="")

    def show_loading_image(self, ctk_image):
        self.video_label.configure(image=ctk_image, text="")

    def update_status(self, text, color=None):
        if color is None:
            color = COLORS["text_secondary"]
        self.status_text.configure(text=text, text_color=color)

    def update_tracking_button(self, is_tracking):
        if is_tracking:
            self.track_button.configure(
                text="Stop Tracking",
                fg_color=COLORS["danger_text"],
                hover_color="#B91C1C",
                text_color="#FFFFFF",
            )
        else:
            self.track_button.configure(
                text="Start Tracking",
                fg_color=COLORS["accent"],
                hover_color=COLORS["accent_hover"],
                text_color="white",
            )
