import customtkinter as ctk
from shrimp_ripper.gui.constants import COLORS, FONT_FAMILY
from shrimp_ripper.gui.utils import enable_scroll_propagation
from shrimp_ripper.computer_vision.cv_logic import list_available_cameras


class SettingsFrame(ctk.CTkScrollableFrame):
    def __init__(self, master, controller, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.controller = controller

        title = ctk.CTkLabel(
            self,
            text="Settings",
            font=ctk.CTkFont(family=FONT_FAMILY, size=28, weight="bold"),
            text_color=COLORS["text_body"],
        )
        title.pack(pady=(0, 20), anchor="w")

        # Notification Section Card
        notif_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        notif_card.pack(fill="x", pady=8)

        self.create_settings_title(notif_card, "Notifications", 1)

        sound_container, self.sound_button = self.create_setting_item_button(
            notif_card,
            "Enable Desktop Alerts",
            command=self.controller.update_settings,
            base_var=self.controller.sound_var,
        )
        sound_container.grid(row=2, column=0, sticky="ew", padx=20)

        bright_container, self.bright_switch = self.create_setting_item_button(
            notif_card,
            "Visual Alerts (Brightness)",
            command=self.controller.update_settings,
            base_var=self.controller.bright_var,
        )
        bright_container.grid(row=3, column=0, sticky="ew", padx=20, pady=(5, 0))

        low_annoyance_container, self.low_annoyance_switch = self.create_setting_item_button(
            notif_card,
            "Low Annoyance Mode (Tray Flicker)",
            command=self.controller.update_settings,
            base_var=self.controller.low_annoyance_var,
        )
        low_annoyance_container.grid(row=4, column=0, sticky="ew", padx=20, pady=(5, 20))

        # Calibration Section
        calib_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        calib_card.pack(fill="x", pady=8)

        self.create_settings_title(calib_card, "Calibration", 1)

        self.calibrate_button = ctk.CTkButton(
            calib_card,
            text="Calibrate ideal posture",
            command=self.controller.calibrate_baseline,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            height=50,
            corner_radius=15,
        )
        self.calibrate_button.grid(row=2, column=0, padx=20, pady=(10, 20), sticky="ew")

        # Threshold Section
        thresh_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        thresh_card.pack(fill="x", pady=8)

        self.create_settings_title(thresh_card, "Posture Sensitivity", 1)

        self.threshold_slider = ctk.CTkSlider(
            thresh_card,
            button_color=COLORS["accent"],
            progress_color=COLORS["sidebar_active"],
            from_=0,
            to=100,
            number_of_steps=100,
            command=self.update_threshold_slider,
        )
        self.threshold_slider.set(self.controller.settings["threshold"])
        self.threshold_slider.grid(row=2, column=0, sticky="ew", padx=20)

        # Bind scroll event to adjust threshold
        self.threshold_slider.bind("<MouseWheel>", self._on_threshold_scroll)
        self.threshold_slider.bind("<Button-4>", self._on_threshold_scroll)
        self.threshold_slider.bind("<Button-5>", self._on_threshold_scroll)

        thresh_info_frame = ctk.CTkFrame(thresh_card, fg_color="transparent")
        thresh_info_frame.grid(row=3, column=0, padx=20, pady=(10, 20), sticky="w")

        ctk.CTkLabel(
            thresh_info_frame,
            text="Current threshold: ",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(side="left")

        self.threshold_entry = ctk.CTkEntry(
            thresh_info_frame,
            width=60,
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        )
        self.threshold_entry.insert(0, str(int(self.controller.settings["threshold"])))
        self.threshold_entry.pack(side="left", padx=5)
        self.threshold_entry.bind(
            "<KeyRelease>", lambda e: self.update_threshold_entry()
        )

        ctk.CTkLabel(
            thresh_info_frame,
            text="%",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(side="left")

        # Alert Timing Section
        timing_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        timing_card.pack(fill="x", pady=8)

        self.create_settings_title(timing_card, "Alert Timing", 1)

        self.grace_slider = ctk.CTkSlider(
            timing_card,
            button_color=COLORS["accent"],
            progress_color=COLORS["sidebar_active"],
            from_=0,
            to=120,
            number_of_steps=120,
            command=self.update_grace_slider,
        )
        self.grace_slider.set(self.controller.settings["grace_period"])
        self.grace_slider.grid(row=2, column=0, sticky="ew", padx=20)

        # Bind scroll event to adjust grace period
        self.grace_slider.bind("<MouseWheel>", self._on_grace_scroll)
        self.grace_slider.bind("<Button-4>", self._on_grace_scroll)
        self.grace_slider.bind("<Button-5>", self._on_grace_scroll)

        grace_info_frame = ctk.CTkFrame(timing_card, fg_color="transparent")
        grace_info_frame.grid(row=3, column=0, padx=20, pady=(10, 20), sticky="w")

        ctk.CTkLabel(
            grace_info_frame,
            text="Grace period: ",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(side="left")

        self.grace_entry = ctk.CTkEntry(
            grace_info_frame,
            width=60,
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        )
        self.grace_entry.insert(0, str(int(self.controller.settings["grace_period"])))
        self.grace_entry.pack(side="left", padx=5)
        self.grace_entry.bind("<KeyRelease>", lambda e: self.update_grace_entry())

        ctk.CTkLabel(
            grace_info_frame,
            text="seconds",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(side="left")

        # Camera Section
        camera_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        camera_card.pack(fill="x", pady=8)

        self.create_settings_title(camera_card, "Camera Settings", 1)

        available_cameras = list_available_cameras()
        camera_options = [f"Camera {i}" for i in available_cameras]
        if not camera_options:
            camera_options = ["No camera detected"]

        current_cam = f"Camera {self.controller.settings['camera_index']}"
        if (
            current_cam not in camera_options
            and camera_options[0] != "No camera detected"
        ):
            current_cam = camera_options[0]

        self.camera_var = ctk.StringVar(value=current_cam)

        camera_container = ctk.CTkFrame(
            camera_card, fg_color=COLORS["surface_accent"], corner_radius=10
        )
        camera_container.grid(row=2, column=0, sticky="ew", padx=20, pady=(5, 20))

        camera_label = ctk.CTkLabel(
            camera_container,
            text="Select Camera",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="normal"),
            text_color=COLORS["text_body"],
            anchor="w",
        )
        camera_label.pack(side="left", padx=15, pady=12, fill=None, expand=True)

        self.camera_menu = ctk.CTkOptionMenu(
            camera_container,
            values=camera_options,
            variable=self.camera_var,
            command=self.update_camera_setting,
            fg_color=COLORS["accent"],
            button_color=COLORS["accent"],
            button_hover_color=COLORS["accent_hover"],
            dropdown_fg_color=COLORS["card_bg"],
            dropdown_hover_color=COLORS["border"],
            dropdown_text_color=COLORS["button_text"],
        )
        self.camera_menu.pack(side="right", padx=15)

        # Enable scrolling on all settings items
        enable_scroll_propagation(
            self, self, ignore_widgets=[self.threshold_slider, self.grace_slider]
        )

    def update_camera_setting(self, value):
        if "Camera" in value:
            try:
                index = int(value.split(" ")[1])
                self.controller.settings["camera_index"] = index

                # If analyzer exists, reset it to use the new camera
                if self.controller.analyzer:
                    was_tracking = self.controller.is_tracking
                    if was_tracking:
                        self.controller.toggle_tracking()  # Stop
                        self.controller.toggle_tracking()  # Start with new camera
                    else:
                        self.controller.analyzer.release()
                        self.controller.analyzer = None
            except (ValueError, IndexError):
                pass

    def create_settings_title(self, master, text, row):
        label = ctk.CTkLabel(
            master,
            text=text,
            font=ctk.CTkFont(family=FONT_FAMILY, size=18, weight="bold"),
            text_color=COLORS["accent"],
        )
        label.grid(row=row, column=0, padx=20, pady=(20, 10), sticky="w")

    def create_setting_item_button(self, master, text, command=None, base_var=False):
        container = ctk.CTkFrame(
            master, fg_color=COLORS["surface_accent"], corner_radius=10
        )

        label = ctk.CTkLabel(
            container,
            text=text,
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="normal"),
            text_color=COLORS["text_body"],
            anchor="w",
        )
        label.pack(side="left", padx=15, pady=12, fill=None, expand=True)

        checkbox = ctk.CTkCheckBox(
            container,
            text=" ",
            command=command,
            variable=base_var,
            onvalue=True,
            offvalue=False,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            corner_radius=6,
            width=24,
            height=24,
        )
        checkbox.pack(side="right", padx=15)

        return container, checkbox

    def update_threshold_slider(self, value):
        self.threshold_entry.delete(0, "end")
        self.threshold_entry.insert(0, str(int(float(value))))
        self.controller.settings["threshold"] = float(value)

    def update_threshold_entry(self):
        try:
            val = self.threshold_entry.get()
            if val == "":
                return
            value = float(val)
            if 0 <= value <= 100:
                self.threshold_slider.set(value)
                self.controller.settings["threshold"] = value
        except ValueError:
            pass

    def update_grace_slider(self, value):
        self.grace_entry.delete(0, "end")
        self.grace_entry.insert(0, str(int(float(value))))
        self.controller.settings["grace_period"] = int(float(value))

    def update_grace_entry(self):
        try:
            val = self.grace_entry.get()
            if val == "":
                return
            value = float(val)
            if 0 <= value <= 120:
                self.grace_slider.set(value)
                self.controller.settings["grace_period"] = int(value)
        except ValueError:
            pass

    def _on_threshold_scroll(self, event):
        """Adjust threshold slider on mouse scroll"""
        if event.num == 4 or (hasattr(event, "delta") and event.delta > 0):
            delta = 2
        elif event.num == 5 or (hasattr(event, "delta") and event.delta < 0):
            delta = -2
        else:
            return

        new_val = max(0, min(100, self.threshold_slider.get() + delta))
        self.threshold_slider.set(new_val)
        self.update_threshold_slider(new_val)
        return "break"

    def _on_grace_scroll(self, event):
        """Adjust grace period slider on mouse scroll"""
        if event.num == 4 or (hasattr(event, "delta") and event.delta > 0):
            delta = 1
        elif event.num == 5 or (hasattr(event, "delta") and event.delta < 0):
            delta = -1
        else:
            return

        new_val = max(0, min(120, self.grace_slider.get() + delta))
        self.grace_slider.set(new_val)
        self.update_grace_slider(new_val)
        return "break"
