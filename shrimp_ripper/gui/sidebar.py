import customtkinter as ctk
from shrimp_ripper.gui.constants import COLORS, FONT_FAMILY, SECONDARY_FONT, SHRIMP_LOGO
from shrimp_ripper.gui.utils import enable_scroll_propagation


class Sidebar(ctk.CTkFrame):
    def __init__(self, master, controller, **kwargs):
        super().__init__(master, corner_radius=0, fg_color=COLORS["sidebar"], **kwargs)
        self.controller = controller
        self.buttons = []

        self.header_frame = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.header_frame.pack(fill="x", side="top")

        self.toggle_btn = ctk.CTkButton(
            self.header_frame,
            width=24,
            height=80,
            text="<",
            fg_color=COLORS["sidebar_hover"],
            hover_color=COLORS["accent"],
            corner_radius=8,
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["button_text"],
            command=self.toggle_sidebar,
        )
        self.toggle_btn.pack(side="right", fill="y", padx=(0, 4), pady=20)

        self.logo_frame = ctk.CTkFrame(
            self.header_frame, fg_color="transparent", corner_radius=0
        )
        self.logo_frame.pack(side="left", fill="both", expand=True, pady=(30, 20))

        self.logo_label = ctk.CTkLabel(
            self.logo_frame,
            text=SHRIMP_LOGO,
            font=ctk.CTkFont(family=SECONDARY_FONT, size=12),
            text_color="#FFFFFF",
            justify="left",
        )
        self.logo_label.pack(padx=20)

        self.logo_tagline = ctk.CTkLabel(
            self.logo_frame,
            text="// posture system online",
            font=ctk.CTkFont(family="monospace", size=10),
            text_color="#55DFFF",
        )
        self.logo_tagline.pack(padx=20, pady=(0, 4))

        self.inner_frame = ctk.CTkScrollableFrame(
            self,
            width=250,
            corner_radius=0,
            fg_color=COLORS["sidebar"],
            label_text="",
            scrollbar_button_color=COLORS["accent"],
            scrollbar_button_hover_color=COLORS["accent_hover"],
        )
        self.inner_frame.pack(side="bottom", fill="both", expand=True)

        spacer = ctk.CTkFrame(self.inner_frame, fg_color="transparent", height=10)
        spacer.pack(fill="x")

        self.nav_feed = self.create_sidebar_button(
            "Active Feed", self.controller.show_feed
        )
        self.nav_reminders = self.create_sidebar_button(
            "Health Reminders", self.controller.show_reminders
        )
        self.nav_dashboard = self.create_sidebar_button(
            "Dashboard", self.controller.show_dashboard
        )
        self.nav_settings = self.create_sidebar_button(
            "Settings", self.controller.show_settings
        )
        self.nav_about = self.create_sidebar_button("About", self.controller.show_about)

        self.version_label = ctk.CTkLabel(
            self.inner_frame,
            text="● SYSTEM READY  /  v1.0.2",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color="#55DFFF",
        )
        self.version_label.pack(side="bottom", padx=30, pady=20, anchor="sw")

        enable_scroll_propagation(self.inner_frame, self.inner_frame)

    def toggle_sidebar(self):
        if self.controller.sidebar_visible:
            self.inner_frame.pack_forget()
            self.logo_frame.pack_forget()
            self.toggle_btn.configure(text=">", width=24)
            self.controller.sidebar_visible = False
        else:
            self.logo_frame.pack(side="left", fill="both", expand=True, pady=(30, 20))
            self.inner_frame.pack(side="bottom", fill="both", expand=True)
            self.toggle_btn.configure(text="<", width=24)
            self.controller.sidebar_visible = True

    def create_sidebar_button(self, text, command):
        button = ctk.CTkButton(
            self.inner_frame,
            text=text,
            command=lambda: self.handle_navigation(button, command),
            fg_color="transparent",
            text_color="#9CA3AF",
            hover_color=COLORS["sidebar_hover"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="normal"),
            anchor="w",
            height=44,
            border_width=0,
            corner_radius=10,
        )
        button.pack(padx=12, pady=3, fill="x")
        self.buttons.append(button)
        return button

    def handle_navigation(self, active_btn, command):
        self.set_active_button(active_btn)
        command()

    def set_active_button(self, active_btn):
        for btn in self.buttons:
            btn.configure(fg_color="transparent", text_color="#9CA3AF")

        active_btn.configure(
            fg_color=COLORS["sidebar_active"], text_color=COLORS["button_text"]
        )
