import time
import customtkinter as ctk
from shrimp_ripper.gui.constants import COLORS, FONT_FAMILY
from shrimp_ripper.gui.utils import enable_scroll_propagation


class Sidebar(ctk.CTkFrame):
    def __init__(self, master, controller, **kwargs):
        super().__init__(master, corner_radius=0, fg_color=COLORS["sidebar"], **kwargs)
        self.controller = controller
        self.buttons = []

        # Header for both Logo and Toggle (Fixed)
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.header_frame.pack(fill="x", side="top")

        # Toggle Button on the right, stretching from the top
        self.toggle_btn = ctk.CTkButton(
            self.header_frame,
            width=16,
            height=80,
            text="<",
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            corner_radius=0,
            command=self.toggle_sidebar,
        )
        self.toggle_btn.pack(side="right", fill="y")

        # Logo frame on the left
        self.logo_frame = ctk.CTkFrame(
            self.header_frame, fg_color="transparent", corner_radius=0
        )
        self.logo_frame.pack(side="left", fill="both", expand=True, pady=(30, 20))

        self.logo_label = ctk.CTkLabel(
            self.logo_frame,
            text="Shrimp Ripper",
            font=ctk.CTkFont(family=FONT_FAMILY, size=32, weight="bold"),
            text_color="#FFFFFF",
        )
        self.logo_label.pack(padx=10)

        # Container for content (Scrollable)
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

        # Create Navigation Buttons
        self.nav_feed = self.create_sidebar_button(
            "Active Feed", self.controller.show_feed
        )
        self.nav_reminders = self.create_sidebar_button(
            "Health Reminders", self.controller.show_reminders
        )

        # Next reminder countdown (small label under button)
        # self.reminder_info = ctk.CTkLabel(
        #     self.inner_frame,
        #     text="Next in: --:--",
        #     font=ctk.CTkFont(family=FONT_FAMILY, size=12),
        #     text_color=COLORS["text_body"]
        # )
        # self.reminder_info.pack(padx=30, pady=(0, 5), anchor="w")

        self.nav_dashboard = self.create_sidebar_button(
            "Dashboard", self.controller.show_dashboard
        )
        self.nav_settings = self.create_sidebar_button(
            "Settings", self.controller.show_settings
        )
        self.nav_about = self.create_sidebar_button("About", self.controller.show_about)

        # Footer/Version info
        self.version_label = ctk.CTkLabel(
            self.inner_frame,
            text="v1.0.2",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color="#A78BFA",
        )
        self.version_label.pack(side="bottom", padx=30, pady=20, anchor="sw")

        # Enable scroll propagation for sidebar items
        enable_scroll_propagation(self.inner_frame, self.inner_frame)

    def toggle_sidebar(self):
        """Toggles the sidebar between collapsed and expanded states."""
        if self.controller.sidebar_visible:
            # Collapse: hide content, keep toggle button
            self.inner_frame.pack_forget()
            self.logo_frame.pack_forget()
            self.toggle_btn.configure(text=">", width=16)
            self.controller.sidebar_visible = False
        else:
            # Expand: show content
            self.logo_frame.pack(side="left", fill="both", expand=True, pady=(30, 20))
            self.inner_frame.pack(side="bottom", fill="both", expand=True)
            self.toggle_btn.configure(text="<", width=16)
            self.controller.sidebar_visible = True

    def create_sidebar_button(self, text, command):
        button = ctk.CTkButton(
            self.inner_frame,
            text=text,
            command=lambda: self.handle_navigation(button, command),
            fg_color="transparent",
            text_color=COLORS["button_text"],
            hover_color="#2D2E5A",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="normal"),
            anchor="w",
            height=45,
            border_width=0,
            corner_radius=10,
        )
        button.pack(padx=20, pady=5, fill="x")
        self.buttons.append(button)
        return button

    def handle_navigation(self, active_btn, command):
        self.set_active_button(active_btn)
        command()

    def set_active_button(self, active_btn):
        # Reset all buttons
        for btn in self.buttons:
            btn.configure(fg_color="transparent", text_color=COLORS["button_text"])

        # Set active button
        active_btn.configure(
            fg_color=COLORS["sidebar_active"], text_color=COLORS["button_text"]
        )

    # def update_reminder_countdown(self):
    #     enabled = self.controller.reminder_var.get()
    #
    #     if not enabled:
    #         self.reminder_info.configure(text="")
    #         return
    #
    #     # Update countdown
    #     elapsed_seconds = time.time() - self.controller.last_reminder_time
    #     remaining_seconds = (self.controller.settings["reminder_interval"] * 60) - elapsed_seconds
    #
    #     if remaining_seconds < 0:
    #         remaining_seconds = 0
    #
    #     mins = int(remaining_seconds // 60)
    #     secs = int(remaining_seconds % 60)
    #     self.reminder_info.configure(text=f"Next in: {mins:02d}:{secs:02d}")
