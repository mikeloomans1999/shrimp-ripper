import customtkinter as ctk
import cv2
from PIL import Image
from postucor.gui.constants import COLORS, FONT_FAMILY


class FeedFrame(ctk.CTkFrame):
    def __init__(self, master, controller, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.controller = controller

        # Header
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 20))

        title = ctk.CTkLabel(
            header_frame,
            text="Active Feed",
            font=ctk.CTkFont(family=FONT_FAMILY, size=28, weight="bold"),
            text_color=COLORS["text_body"],
        )
        title.pack(side="left")

        self.score_indicator = ctk.CTkLabel(
            header_frame,
            text=f"Score: {self.controller.current_score:.0f}",
            font=ctk.CTkFont(family=FONT_FAMILY, size=20, weight="bold"),
            fg_color="#E5E7EB",
            corner_radius=20,
            padx=20,
            pady=10,
            text_color=COLORS["text_body"],
        )
        self.score_indicator.pack(side="right")

        # Controls Area
        controls_frame = ctk.CTkFrame(self, fg_color="transparent")
        controls_frame.pack(fill="x", pady=(0, 20))

        self.track_button = ctk.CTkButton(
            controls_frame,
            text="Start Tracking",
            command=self.controller.toggle_tracking,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=16, weight="bold"),
            height=50,
            corner_radius=15,
            width=200,
        )
        self.track_button.pack(side="left", padx=(0, 20))

        self.video_checkbox = ctk.CTkCheckBox(
            controls_frame,
            text="Show Camera Feed",
            variable=self.controller.video_var,
            command=self.controller.update_settings,
            font=ctk.CTkFont(family=FONT_FAMILY, size=14),
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["text_body"],
            border_color=COLORS["accent"],
            corner_radius=6,
        )
        self.video_checkbox.pack(side="left", padx=10)

        self.status_text = ctk.CTkLabel(
            controls_frame,
            text="Status: Ready",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="normal"),
            text_color=COLORS["text_body"],
        )
        self.status_text.pack(side="left", padx=10)

        # Video Container
        self.video_container = ctk.CTkFrame(
            self,
            fg_color="black",
            corner_radius=20,
            border_width=2,
            border_color=COLORS["sidebar_active"],
        )
        self.video_container.pack(expand=True, fill="both")

        self.video_label = ctk.CTkLabel(
            self.video_container,
            text="Camera Feed Not Active",
            font=ctk.CTkFont(family=FONT_FAMILY, size=16),
            text_color=COLORS["sidebar_active"],
            fg_color="transparent",
        )
        self.video_label.pack(expand=True, fill="both")

    def update_score(self, score, threshold):
        self.score_indicator.configure(text=f"Score: {score:.0f}")
        score_color = COLORS["success"] if score >= threshold else COLORS["danger"]
        self.score_indicator.configure(fg_color=score_color)

    def update_video_feed(self, frame=None, status_text=None, text_color=None):
        if frame is not None:
            cv2image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
            img = Image.fromarray(cv2image)
            imgtk = ctk.CTkImage(light_image=img, dark_image=img, size=(640, 480))
            self.video_label.configure(image=imgtk, text="")
            self.video_label.image = imgtk
        else:
            self.video_label.configure(
                image=None, text=status_text, text_color=text_color
            )

    def update_status(self, text, color=None):
        if color is None:
            color = COLORS["text_body"]
        self.status_text.configure(text=text, text_color=color)

    def update_tracking_button(self, is_tracking):
        if is_tracking:
            self.track_button.configure(
                text="Stop Tracking",
                fg_color=COLORS["danger"],
                hover_color="#FDA4AF",
                text_color="#7F1D1D",
            )
        else:
            self.track_button.configure(
                text="Start Tracking",
                fg_color=COLORS["accent"],
                hover_color=COLORS["accent_hover"],
                text_color="white",
            )
