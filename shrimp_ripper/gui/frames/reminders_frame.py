import customtkinter as ctk
import time
from shrimp_ripper.gui.constants import COLORS, FONT_FAMILY
from shrimp_ripper.gui.utils import enable_scroll_propagation


class RemindersFrame(ctk.CTkScrollableFrame):
    def __init__(self, master, controller, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.controller = controller

        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 20))

        title = ctk.CTkLabel(
            header_frame,
            text="Health Reminders",
            font=ctk.CTkFont(family=FONT_FAMILY, size=28, weight="bold"),
            text_color=COLORS["text_body"],
        )
        title.pack(side="left")

        self.countdown_label = ctk.CTkLabel(
            header_frame,
            text="Next in: --:--",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            fg_color=COLORS["accent"],
            corner_radius=20,
            padx=20,
            pady=8,
            text_color=COLORS["button_text"],
        )
        self.countdown_label.pack(side="right")

        control_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        control_card.pack(fill="x", pady=8)

        self.create_section_title(control_card, "General Settings", 1)

        master_container = ctk.CTkFrame(
            control_card, fg_color=COLORS["surface_accent"], corner_radius=10
        )
        master_container.grid(row=2, column=0, sticky="ew", padx=20, pady=(5, 10))

        ctk.CTkLabel(
            master_container,
            text="Enable Health Reminders",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="normal"),
            text_color=COLORS["text_body"],
            anchor="w",
        ).pack(side="left", padx=15, pady=12)

        self.master_checkbox = ctk.CTkSwitch(
            master_container,
            text="",
            command=self.controller.update_settings,
            variable=self.controller.reminder_var,
            fg_color="#FFFFFF",
            progress_color=COLORS["accent"],
            border_width=1,
            border_color=COLORS["border"],
            button_hover_color=COLORS["accent_hover"],
            width=44,
        )
        self.master_checkbox.pack(side="right", padx=15)

        self.interval_slider = ctk.CTkSlider(
            control_card,
            button_color=COLORS["accent"],
            progress_color=COLORS["sidebar_active"],
            from_=5,
            to=120,
            number_of_steps=23,
            command=self.update_interval_slider,
        )
        self.interval_slider.set(self.controller.settings["reminder_interval"])
        self.interval_slider.grid(row=3, column=0, sticky="ew", padx=20, pady=(10, 0))

        self.interval_slider.bind("<MouseWheel>", self._on_interval_scroll)
        self.interval_slider.bind("<Button-4>", self._on_interval_scroll)
        self.interval_slider.bind("<Button-5>", self._on_interval_scroll)
        self.interval_slider.bind(
            "<ButtonRelease-1>", lambda e: self.controller.persist_settings()
        )

        interval_info_frame = ctk.CTkFrame(control_card, fg_color="transparent")
        interval_info_frame.grid(row=4, column=0, padx=20, pady=(10, 20), sticky="w")

        ctk.CTkLabel(
            interval_info_frame,
            text="Interval: ",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(side="left")

        self.interval_entry = ctk.CTkEntry(
            interval_info_frame,
            width=60,
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        )
        self.interval_entry.insert(
            0, str(int(self.controller.settings["reminder_interval"]))
        )
        self.interval_entry.pack(side="left", padx=5)
        self.interval_entry.bind("<KeyRelease>", lambda e: self.update_interval_entry())

        ctk.CTkLabel(
            interval_info_frame,
            text="minutes",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(side="left")

        phrases_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        phrases_card.pack(fill="x", pady=8)
        phrases_card.columnconfigure(0, weight=1)

        self.create_section_title(phrases_card, "Reminder Phrases", 1)

        self.phrases_container = ctk.CTkFrame(phrases_card, fg_color="transparent")
        self.phrases_container.grid(row=2, column=0, sticky="ew", padx=5, pady=(0, 10))
        self.phrases_container.columnconfigure(0, weight=1)

        self.load_phrases()

        enable_scroll_propagation(self, self, ignore_widgets=[self.interval_slider])

    def create_section_title(self, master, text, row):
        label = ctk.CTkLabel(
            master,
            text=text,
            font=ctk.CTkFont(family=FONT_FAMILY, size=18, weight="bold"),
            text_color=COLORS["accent"],
        )
        label.grid(row=row, column=0, padx=20, pady=(20, 10), sticky="w")

    def load_phrases(self):
        for widget in self.phrases_container.winfo_children():
            widget.destroy()

        for i, reminder in enumerate(self.controller.reminder_manager.reminders):
            self.create_phrase_item(reminder, i)

        add_btn = ctk.CTkButton(
            self.phrases_container,
            text="+ Add New Reminder Phrase",
            command=self.add_new_phrase,
            fg_color="transparent",
            text_color=COLORS["accent"],
            hover_color=COLORS["surface_accent"],
            height=40,
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            border_width=2,
            border_color=COLORS["accent"],
            corner_radius=10,
        )
        add_btn.pack(fill="x", padx=10, pady=(15, 5))

    def create_phrase_item(self, reminder, index):
        item_frame = ctk.CTkFrame(
            self.phrases_container,
            fg_color=COLORS["surface_accent"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        item_frame.pack(fill="x", padx=5, pady=4)

        check_var = ctk.BooleanVar(value=reminder["enabled"])
        checkbox = ctk.CTkSwitch(
            item_frame,
            text="",
            variable=check_var,
            command=lambda: self.toggle_reminder(index, check_var.get()),
            width=40,
            fg_color="#FFFFFF",
            progress_color=COLORS["accent"],
            border_width=1,
            border_color=COLORS["border"],
            button_hover_color=COLORS["accent_hover"],
        )
        checkbox.pack(side="left", padx=(10, 5))

        entry = ctk.CTkEntry(
            item_frame,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
            text_color=COLORS["text_body"],
            height=35,
            corner_radius=8,
        )
        entry.insert(0, reminder["text"])
        entry.pack(side="left", fill="x", expand=True, padx=5, pady=10)

        entry.bind("<FocusOut>", lambda e: self.update_phrase_text(index, entry.get()))
        entry.bind("<Return>", lambda e: self.update_phrase_text(index, entry.get()))

        delete_btn = ctk.CTkButton(
            item_frame,
            text="✕",
            width=30,
            height=30,
            fg_color="transparent",
            text_color=COLORS["danger_text"],
            hover_color=COLORS["danger"],
            font=ctk.CTkFont(size=16, weight="bold"),
            command=lambda: self.delete_phrase(index),
        )
        delete_btn.pack(side="right", padx=10)

    def toggle_reminder(self, index, enabled):
        self.controller.reminder_manager.reminders[index]["enabled"] = enabled

    def update_phrase_text(self, index, text):
        text = text.strip()
        if text:
            self.controller.reminder_manager.reminders[index]["text"] = text

    def add_new_phrase(self):
        self.controller.reminder_manager.add_message(
            "New health reminder...", enabled=True
        )
        self.load_phrases()

    def delete_phrase(self, index):
        if len(self.controller.reminder_manager.reminders) > 1:
            self.controller.reminder_manager.reminders.pop(index)
            self.load_phrases()

    def update_interval_slider(self, value):
        self.interval_entry.delete(0, "end")
        self.interval_entry.insert(0, str(int(float(value))))
        self.controller.settings["reminder_interval"] = int(float(value))

    def update_interval_entry(self):
        try:
            val = self.interval_entry.get()
            if val == "":
                return
            value = float(val)
            if 5 <= value <= 120:
                self.interval_slider.set(value)
                self.controller.settings["reminder_interval"] = int(value)
                self.controller.persist_settings()
        except ValueError:
            pass

    def _on_interval_scroll(self, event):
        if event.num == 4 or (hasattr(event, "delta") and event.delta > 0):
            delta = 5
        elif event.num == 5 or (hasattr(event, "delta") and event.delta < 0):
            delta = -5
        else:
            return

        new_val = max(5, min(120, self.interval_slider.get() + delta))
        self.interval_slider.set(new_val)
        self.update_interval_slider(new_val)
        self.controller.persist_settings()
        return "break"

    def update_countdown(self):
        elapsed_seconds = time.time() - self.controller.last_reminder_time
        remaining_seconds = (
            self.controller.settings["reminder_interval"] * 60
        ) - elapsed_seconds

        if remaining_seconds < 0:
            remaining_seconds = 0

        mins = int(remaining_seconds // 60)
        secs = int(remaining_seconds % 60)
        self.countdown_label.configure(text=f"Next in: {mins:02d}:{secs:02d}")
