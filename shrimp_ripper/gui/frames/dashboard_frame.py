import tkinter as tk
import customtkinter as ctk
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from PIL import Image
import numpy as np
from shrimp_ripper.gui.constants import COLORS, FONT_FAMILY, GAMIFICATION
from shrimp_ripper.gui.utils import enable_scroll_propagation
from shrimp_ripper.utils import get_resource_path

plt.rcParams["font.family"] = "sans-serif"


class DashboardFrame(ctk.CTkScrollableFrame):
    def __init__(self, master, controller, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.controller = controller
        self._drag_data = None
        self._level_icon_cache = {}

        title = ctk.CTkLabel(
            self,
            text="Dashboard",
            font=ctk.CTkFont(family=FONT_FAMILY, size=28, weight="bold"),
            text_color=COLORS["text_body"],
        )
        title.pack(pady=(0, 24), anchor="w")

        # ── Top row: Score Ring (left) + Today's Activity (right) ──
        top_row = ctk.CTkFrame(self, fg_color="transparent")
        top_row.pack(fill="x", pady=(0, 20))
        top_row.columnconfigure(0, weight=0)
        top_row.columnconfigure(1, weight=1)

        self.score_ring_container, self.score_value_label, self.score_ring_canvas = (
            self._build_score_ring(top_row)
        )
        self.score_ring_container.grid(row=0, column=0, padx=(0, 20), sticky="nsew")

        # ── Gamification Panel (inserted) ──
        self.gamification_panel = self._build_gamification_panel(top_row)
        self.gamification_panel.grid(row=0, column=1, padx=(0, 20), sticky="nsew")

        self.activity_frame = self._build_activity_panel(top_row)
        self.activity_frame.grid(row=0, column=2, sticky="nsew")

        top_row.columnconfigure(0, weight=0)
        top_row.columnconfigure(1, weight=1)
        top_row.columnconfigure(2, weight=1)

        # ── Score Quality Tiers ──
        self.tiers_container = self._build_tiers(self)
        self.tiers_container.pack(fill="x", pady=(0, 20))

        # ── Interval Selector ──
        self.interval_var = ctk.StringVar(value="day")
        self.interval_selector = ctk.CTkSegmentedButton(
            self,
            values=["minute", "hour", "day"],
            command=self._on_interval_change,
            variable=self.interval_var,
            fg_color=COLORS["card_bg"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["card_bg"],
            unselected_hover_color=COLORS["border"],
            text_color=COLORS["text_body"],
        )
        self.interval_selector.pack(pady=(10, 10), anchor="w")

        # ── Posture Score Over Time ──
        self.time_fig = Figure(figsize=(7, 3.5), dpi=100)
        self.time_fig.patch.set_facecolor(COLORS["card_bg"])
        self.time_ax = self.time_fig.add_subplot(111)
        self.time_ax.set_facecolor(COLORS["card_bg"])
        self.time_annot = self.time_ax.annotate(
            "",
            xy=(0, 0),
            xytext=(15, 20),
            textcoords="offset points",
            bbox=dict(
                boxstyle="round,pad=0.4",
                fc="#1A1B3A",
                ec="none",
                alpha=0.85,
            ),
            color="#FFFFFF",
            fontsize=9,
        )
        self.time_annot.set_visible(False)

        time_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        time_card.pack(fill="x", pady=(0, 20))

        self.time_canvas = FigureCanvasTkAgg(self.time_fig, master=time_card)
        self.time_canvas.get_tk_widget().pack(expand=True, fill="both", padx=8, pady=8)

        # ── Bottom row: Weekly Usage + Stat Cards ──
        bottom_row = ctk.CTkFrame(self, fg_color="transparent")
        bottom_row.pack(fill="x", pady=(0, 10))
        bottom_row.columnconfigure(0, weight=2)
        bottom_row.columnconfigure(1, weight=1)

        self.weekly_fig = Figure(figsize=(4, 3), dpi=100)
        self.weekly_fig.patch.set_facecolor(COLORS["card_bg"])
        self.weekly_ax = self.weekly_fig.add_subplot(111)
        self.weekly_ax.set_facecolor(COLORS["card_bg"])

        weekly_card = ctk.CTkFrame(
            bottom_row,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        weekly_card.grid(row=0, column=0, padx=(0, 10), sticky="nsew")

        ctk.CTkLabel(
            weekly_card,
            text="Daily Usage",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(anchor="w", padx=16, pady=(14, 4))

        self.weekly_canvas = FigureCanvasTkAgg(self.weekly_fig, master=weekly_card)
        self.weekly_canvas.get_tk_widget().pack(expand=True, fill="both", padx=8, pady=4)

        # Stat cards (2x2 grid)
        stats_card = ctk.CTkFrame(
            bottom_row,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        stats_card.grid(row=0, column=1, sticky="nsew")
        stats_card.rowconfigure((0, 1, 2), weight=1)
        stats_card.columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            stats_card,
            text="Statistics",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(14, 4))

        self.stat_cards = {}
        stat_defs = [
            ("improvements", "Improvements", "0", 1, 0),
            ("total_hours", "Total Used", "0.0h", 1, 1),
            ("good_hours", "Good Posture", "0.0h", 2, 0),
            ("bad_hours", "Bad Posture", "0.0h", 2, 1),
        ]
        for key, title, default_val, row, col in stat_defs:
            card = self._build_stat_card(stats_card, title, default_val, row, col)
            self.stat_cards[key] = card

        # ── Connect chart events ──
        self.time_canvas.mpl_connect("motion_notify_event", self._on_motion_time)
        self.time_canvas.mpl_connect("button_press_event", self._on_press)
        self.time_canvas.mpl_connect("button_release_event", self._on_release)
        self.time_canvas.mpl_connect("scroll_event", self._on_scroll_time)
        self.weekly_canvas.mpl_connect("motion_notify_event", self._on_motion_weekly)
        self.weekly_canvas.mpl_connect("button_press_event", self._on_press)
        self.weekly_canvas.mpl_connect("button_release_event", self._on_release)
        self.weekly_canvas.mpl_connect("scroll_event", self._on_scroll_weekly)

        enable_scroll_propagation(self, self)

    # ═══════════════════════════════════════════════════════════
    #  Build helpers
    # ═══════════════════════════════════════════════════════════

    def _build_score_ring(self, parent):
        container = ctk.CTkFrame(
            parent,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        inner = ctk.CTkFrame(container, fg_color="transparent")
        inner.pack(padx=20, pady=(20, 10))

        ring_size = 180
        canvas = tk.Canvas(
            inner,
            width=ring_size,
            height=ring_size,
            highlightthickness=0,
            bg=COLORS["card_bg"],
        )
        canvas.pack()

        center = ring_size // 2
        radius = 72
        ring_width = 14

        canvas.create_oval(
            center - radius,
            center - radius,
            center + radius,
            center + radius,
            outline=COLORS["accent_light"],
            width=ring_width,
        )

        self._score_ring_id = canvas.create_arc(
            center - radius,
            center - radius,
            center + radius,
            center + radius,
            start=90,
            extent=0,
            outline=COLORS["score_excellent"],
            width=ring_width,
            style="arc",
        )

        score_text_id = canvas.create_text(
            center,
            center - 10,
            text="--",
            font=("Inter", 36, "bold"),
            fill=COLORS["text_body"],
        )
        label_text_id = canvas.create_text(
            center,
            center + 28,
            text="Average Score",
            font=("Inter", 11),
            fill=COLORS["text_secondary"],
        )

        ctk.CTkLabel(
            container,
            text="Current Posture",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(pady=(0, 18))

        return container, (canvas, score_text_id, label_text_id), canvas

    def _load_level_icon(self, level):
        """Returns the level-up icon as a CTkImage, cached per level.

        Rendered as a pre-baked PNG rather than drawing the emoji as text:
        Tk can't render color emoji fonts (like Noto Color Emoji) on this
        platform at all - it falls back to the "notdef" tofu glyph - so the
        actual pixels are baked in at asset-creation time instead of relying
        on Tk's font rendering for it.
        """
        if level not in self._level_icon_cache:
            path = get_resource_path(f"shrimp_ripper/gui/icons/levels/level_{level}.png")
            image = Image.open(path)
            self._level_icon_cache[level] = ctk.CTkImage(
                light_image=image, dark_image=image, size=(32, 32)
            )
        return self._level_icon_cache[level]

    def _build_gamification_panel(self, parent):
        frame = ctk.CTkFrame(
            parent,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        inner = ctk.CTkFrame(frame, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=20, pady=16)

        header = ctk.CTkFrame(inner, fg_color="transparent")
        header.pack(fill="x", pady=(0, 10))

        self.level_badge = ctk.CTkLabel(
            header,
            text="Lv.1",
            font=ctk.CTkFont(family=FONT_FAMILY, size=24, weight="bold"),
            text_color=COLORS["accent"],
        )
        self.level_badge.pack(side="left")

        self.shrimp_emoji_label = ctk.CTkLabel(
            header,
            text="",
            image=self._load_level_icon(1),
        )
        self.shrimp_emoji_label.pack(side="right")

        self.shrimp_title_label = ctk.CTkLabel(
            inner,
            text="Plankton Pipsqueak",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        )
        self.shrimp_title_label.pack(anchor="w")

        self.xp_status_label = ctk.CTkLabel(
            inner,
            text="0 / 30 XP",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11),
            text_color=COLORS["text_secondary"],
        )
        self.xp_status_label.pack(anchor="w", pady=(2, 8))

        self.xp_progress = ctk.CTkProgressBar(
            inner,
            fg_color=COLORS["accent_light"],
            progress_color=COLORS["accent"],
            height=8,
        )
        self.xp_progress.pack(fill="x")
        self.xp_progress.set(0)

        return frame

    def _build_activity_panel(self, parent):
        frame = ctk.CTkFrame(
            parent,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )

        header_frame = ctk.CTkFrame(frame, fg_color="transparent")
        header_frame.pack(fill="x", padx=20, pady=(18, 8))
        ctk.CTkLabel(
            header_frame,
            text="Today's Activity",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(side="left")

        self.status_badge = ctk.CTkLabel(
            header_frame,
            text="--",
            font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
            text_color=COLORS["card_bg"],
            fg_color=COLORS["text_muted"],
            corner_radius=8,
            padx=10,
            pady=2,
        )
        self.status_badge.pack(side="right")

        content = ctk.CTkFrame(frame, fg_color="transparent")
        content.pack(fill="both", padx=20, pady=(0, 16))

        # Good posture row
        self.good_bar_container = ctk.CTkFrame(
            content, fg_color="transparent", height=44
        )
        self.good_bar_container.pack(fill="x", pady=(0, 4))
        self.good_bar_container.pack_propagate(False)

        bar_bg_good = ctk.CTkFrame(
            self.good_bar_container,
            fg_color=COLORS["score_excellent_bg"],
            corner_radius=6,
            height=36,
        )
        bar_bg_good.pack(fill="x", pady=(0, 0))
        bar_bg_good.pack_propagate(False)

        self.good_bar_fill = ctk.CTkFrame(
            bar_bg_good,
            fg_color=COLORS["score_excellent"],
            corner_radius=6,
            height=36,
        )
        self.good_bar_fill.pack(side="left", fill="y")

        ctk.CTkLabel(
            self.good_bar_container,
            text="Good Posture",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color=COLORS["text_body"],
        ).place(x=0, y=0)
        self.good_hours_label = ctk.CTkLabel(
            self.good_bar_container,
            text="0.0h",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color=COLORS["text_body"],
        )
        self.good_hours_label.place(relx=1.0, y=22, anchor="e")

        # Bad posture row
        self.bad_bar_container = ctk.CTkFrame(
            content, fg_color="transparent", height=44
        )
        self.bad_bar_container.pack(fill="x", pady=(4, 0))
        self.bad_bar_container.pack_propagate(False)

        bar_bg_bad = ctk.CTkFrame(
            self.bad_bar_container,
            fg_color=COLORS["score_poor_bg"],
            corner_radius=6,
            height=36,
        )
        bar_bg_bad.pack(fill="x", pady=(0, 0))
        bar_bg_bad.pack_propagate(False)

        self.bad_bar_fill = ctk.CTkFrame(
            bar_bg_bad,
            fg_color=COLORS["score_poor"],
            corner_radius=6,
            height=36,
        )
        self.bad_bar_fill.pack(side="left", fill="y")

        ctk.CTkLabel(
            self.bad_bar_container,
            text="Bad Posture",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color=COLORS["text_body"],
        ).place(x=0, y=0)
        self.bad_hours_label = ctk.CTkLabel(
            self.bad_bar_container,
            text="0.0h",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color=COLORS["text_body"],
        )
        self.bad_hours_label.place(relx=1.0, y=22, anchor="e")

        # Trend row
        trend_frame = ctk.CTkFrame(frame, fg_color="transparent")
        trend_frame.pack(fill="x", padx=20, pady=(0, 16))

        ctk.CTkLabel(
            trend_frame,
            text="Trend:",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color=COLORS["text_secondary"],
        ).pack(side="left")

        self.trend_icon = ctk.CTkLabel(
            trend_frame,
            text="→",
            font=ctk.CTkFont(family=FONT_FAMILY, size=16),
            text_color=COLORS["text_secondary"],
        )
        self.trend_icon.pack(side="left", padx=(4, 0))

        self.trend_label = ctk.CTkLabel(
            trend_frame,
            text="No data yet",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color=COLORS["text_secondary"],
        )
        self.trend_label.pack(side="left", padx=(4, 0))

        return frame

    def _build_tiers(self, parent):
        container = ctk.CTkFrame(
            parent,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=16,
        )
        inner = ctk.CTkFrame(container, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=14)

        ctk.CTkLabel(
            inner,
            text="Score Quality Breakdown",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(anchor="w", pady=(0, 10))

        tiers_frame = ctk.CTkFrame(inner, fg_color="transparent")
        tiers_frame.pack(fill="x")

        tier_configs = [
            ("≥ 90", "Excellent", COLORS["score_excellent"], COLORS["score_excellent_bg"]),
            ("≥ 80", "Good", COLORS["score_good"], COLORS["score_good_bg"]),
            ("≥ 70", "Fair", COLORS["score_fair"], COLORS["score_fair_bg"]),
            ("≥ 60", "Okay", COLORS["score_poor"], COLORS["score_poor_bg"]),
            ("< 60", "Poor", COLORS["score_poor"], COLORS["score_poor_bg"]),
        ]

        self.tier_labels = {}
        for i, (label, sublabel, color, bg_color) in enumerate(tier_configs):
            tier = ctk.CTkFrame(
                tiers_frame,
                fg_color=bg_color,
                corner_radius=10,
                border_width=0,
            )
            tier.pack(side="left", fill="x", expand=True, padx=(0, 8 if i < 4 else 0))

            pct_label = ctk.CTkLabel(
                tier,
                text="--%",
                font=ctk.CTkFont(family=FONT_FAMILY, size=18, weight="bold"),
                text_color=color,
            )
            pct_label.pack(pady=(10, 0))

            ctk.CTkLabel(
                tier,
                text=sublabel,
                font=ctk.CTkFont(family=FONT_FAMILY, size=10),
                text_color=COLORS["text_secondary"],
            ).pack(pady=(0, 2))

            ctk.CTkLabel(
                tier,
                text=label,
                font=ctk.CTkFont(family=FONT_FAMILY, size=10, weight="bold"),
                text_color=color,
            ).pack(pady=(0, 10))

            self.tier_labels[label] = pct_label

        return container

    def _build_stat_card(self, parent, title, default_val, row, col):
        card = ctk.CTkFrame(
            parent,
            fg_color=COLORS["surface"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        card.grid(row=row, column=col, padx=8, pady=6, sticky="nsew")
        card.columnconfigure(0, weight=1)

        val_label = ctk.CTkLabel(
            card,
            text=default_val,
            font=ctk.CTkFont(family=FONT_FAMILY, size=20, weight="bold"),
            text_color=COLORS["accent"],
        )
        val_label.pack(pady=(10, 0))

        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(family=FONT_FAMILY, size=10),
            text_color=COLORS["text_secondary"],
        ).pack(pady=(0, 10))

        return val_label

    # ═══════════════════════════════════════════════════════════
    #  Public refresh
    # ═══════════════════════════════════════════════════════════

    def refresh_dashboard(self):
        threshold = self.controller.settings["threshold"]
        stats = self.controller.db.get_stats(threshold=threshold)
        trend = self.controller.db.get_trend(threshold=threshold)

        self._refresh_score_ring(stats["avg_score"])
        self._refresh_gamification(stats["xp"], stats["level"])
        self._refresh_activity(stats, trend, threshold)
        self._refresh_tiers(stats["sectional_data"])
        self._refresh_stat_cards(stats, trend)
        self._refresh_time_graph()
        self._refresh_weekly_graph(stats["weekly_usage"])

    def _refresh_gamification(self, xp, level):
        levels = GAMIFICATION["levels"]
        lv_data = next((l for l in levels if l["level"] == level), levels[0])
        next_lv_data = next((l for l in levels if l["level"] == level + 1), None)

        self.level_badge.configure(text=f"Lv.{level}")
        self.shrimp_emoji_label.configure(image=self._load_level_icon(lv_data["level"]))
        self.shrimp_title_label.configure(text=lv_data["title"])

        if next_lv_data:
            req_xp = next_lv_data["xp"]
            prev_req = lv_data["xp"]
            progress = (xp - prev_req) / (req_xp - prev_req)
            self.xp_status_label.configure(text=f"{xp} / {req_xp} XP")
            self.xp_progress.set(max(0, min(1, progress)))
        else:
            self.xp_status_label.configure(text=f"{xp} XP (MAX LEVEL)")
            self.xp_progress.set(1)

    # ═══════════════════════════════════════════════════════════
    #  Score ring
    # ═══════════════════════════════════════════════════════════

    def _get_score_color(self, score):
        if score >= 80:
            return COLORS["score_excellent"]
        elif score >= 60:
            return COLORS["score_good"]
        elif score >= 40:
            return COLORS["score_fair"]
        else:
            return COLORS["score_poor"]

    def _get_score_label(self, score):
        if score >= 90:
            return "Excellent"
        elif score >= 75:
            return "Great"
        elif score >= 60:
            return "Good"
        elif score >= 40:
            return "Fair"
        else:
            return "Needs Work"

    def _refresh_score_ring(self, avg_score):
        canvas, score_text_id, label_text_id = self.score_value_label
        color = self._get_score_color(avg_score)
        extent = max(0, (avg_score / 100.0) * 360)

        canvas.itemconfig(self._score_ring_id, extent=extent, outline=color)
        canvas.itemconfig(score_text_id, text=f"{avg_score:.0f}", fill=color)

        badge_color = color
        self.status_badge.configure(
            text=self._get_score_label(avg_score),
            fg_color=badge_color,
        )

    # ═══════════════════════════════════════════════════════════
    #  Activity panel
    # ═══════════════════════════════════════════════════════════

    def _refresh_activity(self, stats, trend, threshold):
        total = stats["good_hours"] + stats["bad_hours"]
        good_pct = (stats["good_hours"] / total * 100) if total > 0 else 0

        self.good_hours_label.configure(text=f"{stats['good_hours']:.1f}h")
        self.bad_hours_label.configure(text=f"{stats['bad_hours']:.1f}h")

        bar_max = 280
        self.good_bar_fill.configure(width=max(8, int(bar_max * good_pct / 100)))
        self.bad_bar_fill.configure(width=max(8, int(bar_max * (100 - good_pct) / 100)))

        if trend["direction"] == "up":
            self.trend_icon.configure(text="↑", text_color=COLORS["trend_up"])
            change = trend["change_pct"]
            self.trend_label.configure(
                text=f"Up {abs(change):.1f} pts",
                text_color=COLORS["trend_up"],
            )
        elif trend["direction"] == "down":
            self.trend_icon.configure(text="↓", text_color=COLORS["trend_down"])
            change = trend["change_pct"]
            self.trend_label.configure(
                text=f"Down {abs(change):.1f} pts",
                text_color=COLORS["trend_down"],
            )
        else:
            self.trend_icon.configure(text="→", text_color=COLORS["text_secondary"])
            self.trend_label.configure(
                text="Stable",
                text_color=COLORS["text_secondary"],
            )

    # ═══════════════════════════════════════════════════════════
    #  Quality tiers
    # ═══════════════════════════════════════════════════════════

    def _refresh_tiers(self, sectional_data):
        for label_key, pct_label in self.tier_labels.items():
            threshold = int(label_key.replace("≥ ", "").replace("< ", ""))
            if label_key.startswith("<"):
                pct = 100 - sectional_data.get(threshold, 0)
            else:
                pct = sectional_data.get(threshold, 0)
            pct_label.configure(text=f"{pct:.0f}%")

    # ═══════════════════════════════════════════════════════════
    #  Stat cards
    # ═══════════════════════════════════════════════════════════

    def _refresh_stat_cards(self, stats, trend):
        self.stat_cards["improvements"].configure(text=f"{stats['improvements']}")
        self.stat_cards["total_hours"].configure(text=f"{stats['total_hours']:.1f}h")
        self.stat_cards["good_hours"].configure(text=f"{stats['good_hours']:.1f}h")
        self.stat_cards["bad_hours"].configure(text=f"{stats['bad_hours']:.1f}h")

    # ═══════════════════════════════════════════════════════════
    #  Time graph
    # ═══════════════════════════════════════════════════════════

    def _on_interval_change(self, value):
        self._refresh_time_graph()

    def _refresh_time_graph(self):
        interval = self.interval_var.get()
        scores = self.controller.db.get_scores(interval=interval)
        warnings = self.controller.db.get_warnings()
        self.time_ax.clear()

        self.time_annot = self.time_ax.annotate(
            "",
            xy=(0, 0),
            xytext=(15, 20),
            textcoords="offset points",
            bbox=dict(
                boxstyle="round,pad=0.4",
                fc="#1A1B3A",
                ec="none",
                alpha=0.85,
            ),
            color="#FFFFFF",
            fontsize=9,
        )
        self.time_annot.set_visible(False)

        if not scores:
            self.time_ax.text(
                0.5,
                0.5,
                "No data available yet.",
                horizontalalignment="center",
                verticalalignment="center",
                transform=self.time_ax.transAxes,
                color=COLORS["text_secondary"],
                fontsize=11,
            )
            self.time_canvas.draw()
            return

        scores.reverse()
        times = [mdates.datestr2num(ts) for _, _, ts, _ in scores]
        scores_vals = [score for _, score, _, _ in scores]

        if interval == "minute":
            self.time_bar_width = 0.0005
        elif interval == "hour":
            self.time_bar_width = 0.03
        else:
            self.time_bar_width = 0.7

        bars = self.time_ax.bar(
            times,
            scores_vals,
            width=self.time_bar_width,
            color=COLORS["accent"],
            alpha=0.85,
            edgecolor="none",
        )

        for bar, val in zip(bars, scores_vals):
            bar.set_color(self._get_score_color(val))

        # Plot warnings as red markers on the timeline
        if warnings and interval == "minute":
            warning_times = [mdates.datestr2num(w) for w in warnings]
            # Filter warnings to match the time range of scores
            min_t, max_t = min(times), max(times)
            relevant_warnings = [wt for wt in warning_times if min_t <= wt <= max_t]
            if relevant_warnings:
                self.time_ax.scatter(
                    relevant_warnings,
                    [105] * len(relevant_warnings),
                    color=COLORS["score_poor"],
                    s=20,
                    marker="v",
                    label="Slouch Alert",
                    zorder=5,
                )

        self._style_time_axis(interval, times)
        self.time_canvas.draw()
        self.time_xdata = times
        self.time_ydata = scores_vals

    def _style_time_axis(self, interval, times):
        self.time_ax.set_title(
            "Posture Score Over Time",
            fontsize=13,
            fontweight="bold",
            color=COLORS["text_body"],
            pad=12,
        )
        self.time_ax.set_ylabel("Score (%)", color=COLORS["text_secondary"], fontsize=10)
        self.time_ax.set_ylim(0, 110)
        self.time_ax.yaxis.set_ticks(range(0, 101, 20))
        self.time_ax.grid(True, axis="y", linestyle="--", alpha=0.25, color="#D1D5DB")
        self.time_ax.spines["top"].set_visible(False)
        self.time_ax.spines["right"].set_visible(False)
        self.time_ax.spines["left"].set_color(COLORS["border"])
        self.time_ax.spines["bottom"].set_color(COLORS["border"])
        self.time_ax.tick_params(colors=COLORS["text_muted"], labelsize=8)

        if interval == "minute":
            self.time_ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        elif interval == "hour":
            self.time_ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
        else:
            self.time_ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
            self.time_ax.xaxis.set_major_locator(mdates.DayLocator())
        self.time_fig.autofmt_xdate(rotation=45)

        if interval == "day":
            if len(times) > 7:
                self.time_ax.set_xlim(times[-7] - 0.5, times[-1] + 0.5)
            elif len(times) > 0:
                self.time_ax.set_xlim(times[0] - 0.5, times[-1] + 0.5)
        else:
            if len(times) > 30:
                view_range = self.time_bar_width * 45
                self.time_ax.set_xlim(
                    times[-1] - view_range, times[-1] + self.time_bar_width * 2
                )
            else:
                self.time_ax.set_xlim(
                    times[0] - self.time_bar_width * 2,
                    times[-1] + self.time_bar_width * 2,
                )

    # ═══════════════════════════════════════════════════════════
    #  Weekly graph
    # ═══════════════════════════════════════════════════════════

    def _refresh_weekly_graph(self, weekly_usage):
        self.weekly_ax.clear()
        self.weekly_ax.set_facecolor(COLORS["card_bg"])

        if not weekly_usage:
            self.weekly_ax.text(
                0.5,
                0.5,
                "No usage data yet.",
                horizontalalignment="center",
                verticalalignment="center",
                transform=self.weekly_ax.transAxes,
                color=COLORS["text_secondary"],
                fontsize=10,
            )
            self.weekly_canvas.draw()
            return

        days = [d[0] for d in weekly_usage]
        hours = [d[1] for d in weekly_usage]
        dates = [mdates.datestr2num(d) for d in days]
        max_hours = max(hours) if hours else 1

        bar_colors = [
            self._get_score_color(min(100, max(0, (h / max_hours) * 100)))
            for h in hours
        ]

        self.weekly_ax.bar(
            dates, hours, width=0.65, color=bar_colors, edgecolor="none", alpha=0.85
        )

        self.weekly_ax.set_title(
            "Daily Usage (Hours)",
            fontsize=11,
            fontweight="bold",
            color=COLORS["text_body"],
            pad=8,
        )
        self.weekly_ax.set_ylabel("Hours", color=COLORS["text_secondary"], fontsize=9)
        self.weekly_ax.yaxis.set_ticks(
            [i for i in range(0, int(max_hours) + 2, max(1, int(max_hours) // 3))]
        )
        self.weekly_ax.grid(True, axis="y", linestyle="--", alpha=0.2, color="#D1D5DB")
        self.weekly_ax.spines["top"].set_visible(False)
        self.weekly_ax.spines["right"].set_visible(False)
        self.weekly_ax.spines["left"].set_color(COLORS["border"])
        self.weekly_ax.spines["bottom"].set_color(COLORS["border"])
        self.weekly_ax.tick_params(colors=COLORS["text_muted"], labelsize=8)
        self.weekly_ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
        self.weekly_ax.xaxis.set_major_locator(mdates.DayLocator())
        self.weekly_fig.autofmt_xdate(rotation=45)

        self.weekly_fig.tight_layout(pad=1.5)

        if len(dates) > 7:
            self.weekly_ax.set_xlim(dates[-7] - 0.5, dates[-1] + 0.5)
        elif len(dates) > 0:
            self.weekly_ax.set_xlim(dates[0] - 0.5, dates[-1] + 0.5)

        self.weekly_canvas.draw()

    # ═══════════════════════════════════════════════════════════
    #  Chart interactions
    # ═══════════════════════════════════════════════════════════

    def _on_press(self, event):
        if event.inaxes in [self.time_ax, self.weekly_ax]:
            self._drag_data = {
                "x": event.x,
                "xlim": event.inaxes.get_xlim(),
                "ax": event.inaxes,
            }

    def _on_release(self, event):
        self._drag_data = None

    def _on_motion_time(self, event):
        if self._drag_data and self._drag_data["ax"] == self.time_ax:
            self._handle_drag(event)
            if self.time_annot.get_visible():
                self.time_annot.set_visible(False)
                self.time_canvas.draw_idle()
        else:
            self._hover_time(event)

    def _on_motion_weekly(self, event):
        if self._drag_data and self._drag_data["ax"] == self.weekly_ax:
            self._handle_drag(event)

    def _handle_drag(self, event):
        if not self._drag_data or event.x is None:
            return
        ax = self._drag_data["ax"]
        dx_pixels = event.x - self._drag_data["x"]
        bbox = ax.get_window_extent()
        width_pixels = bbox.width
        if width_pixels == 0:
            return
        orig_xlim = self._drag_data["xlim"]
        dx_data = dx_pixels * (orig_xlim[1] - orig_xlim[0]) / width_pixels
        ax.set_xlim(orig_xlim[0] - dx_data, orig_xlim[1] - dx_data)
        ax.figure.canvas.draw_idle()

    def _on_scroll_weekly(self, event):
        if event.inaxes != self.weekly_ax:
            return
        cur_xlim = self.weekly_ax.get_xlim()
        range_x = cur_xlim[1] - cur_xlim[0]
        shift = -range_x * 0.2 if event.button == "up" else range_x * 0.2
        self.weekly_ax.set_xlim([cur_xlim[0] + shift, cur_xlim[1] + shift])
        self.weekly_canvas.draw_idle()

    def _on_scroll_time(self, event):
        if event.inaxes != self.time_ax:
            return
        cur_xlim = self.time_ax.get_xlim()
        range_x = cur_xlim[1] - cur_xlim[0]
        shift = -range_x * 0.2 if event.button == "up" else range_x * 0.2
        self.time_ax.set_xlim([cur_xlim[0] + shift, cur_xlim[1] + shift])
        self.time_canvas.draw_idle()

    def _hover_time(self, event):
        if event.inaxes == self.time_ax:
            if hasattr(self, "time_xdata") and len(self.time_xdata) > 0:
                idx = np.argmin(np.abs(np.array(self.time_xdata) - event.xdata))
                if np.abs(self.time_xdata[idx] - event.xdata) < (
                    self.time_bar_width * 2
                ):
                    x, y = self.time_xdata[idx], self.time_ydata[idx]
                    self.time_annot.xy = (x, y)
                    interval = self.interval_var.get()
                    if interval == "minute":
                        time_str = mdates.num2date(x).strftime("%H:%M")
                    elif interval == "hour":
                        time_str = mdates.num2date(x).strftime("%m-%d %H:%M")
                    else:
                        time_str = mdates.num2date(x).strftime("%b %d")
                    self.time_annot.set_text(f"Score: {y:.0f}%\n{time_str}")
                    self.time_annot.set_visible(True)
                    self.time_canvas.draw_idle()
                    return
        if self.time_annot.get_visible():
            self.time_annot.set_visible(False)
            self.time_canvas.draw_idle()
