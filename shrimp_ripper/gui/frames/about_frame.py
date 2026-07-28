import customtkinter as ctk
from shrimp_ripper.gui.constants import COLORS, FONT_FAMILY


class AboutFrame(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        title = ctk.CTkLabel(
            self,
            text="About Shrimp Ripper",
            font=ctk.CTkFont(family=FONT_FAMILY, size=28, weight="bold"),
            text_color=COLORS["text_body"],
        )
        title.pack(pady=(0, 20), anchor="w")

        card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        card.pack(expand=True, fill="both", pady=(0, 20))

        content = (
            "Programmers have a tendency to hunch forward when tackling difficult problems -- "
            "craning their neck toward the screen and holding poor posture for extended periods. "
            "Over time, this leads to neck strain, back pain, and lasting discomfort.\n\n"
            "Shrimp Ripper uses your webcam and MediaPipe pose detection to monitor your posture in "
            "real time. When your posture slips below a configurable threshold, you receive a "
            "gentle reminder to sit up straight. The built-in dashboard tracks your progress over "
            "time so you can see the improvement.\n\n"
            "Built with Python, CustomTkinter, OpenCV, and Google MediaPipe.\n"
            "Created by Mike Loomans."
        )

        self.about_textbox = ctk.CTkTextbox(
            card,
            fg_color="transparent",
            text_color=COLORS["text_body"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=14),
            wrap="word",
            scrollbar_button_color=COLORS["accent"],
            scrollbar_button_hover_color=COLORS["accent_hover"],
        )
        self.about_textbox.pack(expand=True, fill="both", padx=30, pady=30)
        self.about_textbox.insert("0.0", content)
        self.about_textbox.configure(state="disabled")
