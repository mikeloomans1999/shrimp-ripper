import customtkinter as ctk
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import numpy as np
from postucor.gui.constants import COLORS, FONT_FAMILY

from postucor.gui.utils import enable_scroll_propagation


class DashboardFrame(ctk.CTkScrollableFrame):
    def __init__(self, master, controller, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.controller = controller

        title = ctk.CTkLabel(
            self,
            text="Dashboard",
            font=ctk.CTkFont(family=FONT_FAMILY, size=28, weight="bold"),
            text_color=COLORS["text_body"],
        )
        title.pack(pady=(0, 20), anchor="w")

        # --- Summary Statistics Section ---
        self.stats_container = ctk.CTkFrame(self, fg_color="transparent")
        self.stats_container.pack(fill="x", pady=(0, 20))

        # 4 Stats Cards
        self.improvements_card = self.create_stat_card(
            self.stats_container, "Posture Improvements", "0", 0, 0
        )
        self.total_hours_card = self.create_stat_card(
            self.stats_container, "Total Used", "0.0h", 0, 1
        )
        self.good_hours_card = self.create_stat_card(
            self.stats_container, "Good Posture", "0.0h", 1, 0
        )
        self.bad_hours_card = self.create_stat_card(
            self.stats_container, "Bad Posture", "0.0h", 1, 1
        )

        # Configure weights for the grid
        self.stats_container.columnconfigure((0, 1), weight=1)

        # --- Top Visuals (Doughnut & Sectional) ---
        top_visuals = ctk.CTkFrame(self, fg_color="transparent")
        top_visuals.pack(fill="x", pady=(0, 20))
        top_visuals.columnconfigure((0, 1), weight=1)

        # Doughnut Chart Card
        doughnut_card = ctk.CTkFrame(
            top_visuals,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=20,
        )
        doughnut_card.grid(row=0, column=0, columnspan=2, padx=0, sticky="nsew")

        self.doughnut_fig = Figure(figsize=(3, 3), dpi=100)
        self.doughnut_ax = self.doughnut_fig.add_subplot(111)
        self.doughnut_annot = self.doughnut_ax.annotate(
            "",
            xy=(0, 0),
            xytext=(20, 20),
            textcoords="offset points",
            bbox=dict(
                boxstyle="round", fc=COLORS["card_bg"], ec=COLORS["border"], alpha=0.9
            ),
            arrowprops=dict(arrowstyle="->"),
        )
        self.doughnut_annot.set_visible(False)
        self.doughnut_canvas = FigureCanvasTkAgg(
            self.doughnut_fig, master=doughnut_card
        )
        self.doughnut_canvas.get_tk_widget().pack(
            expand=True, fill="both", padx=10, pady=10
        )

        # --- Time Selection ---
        self.interval_var = ctk.StringVar(value="day")
        self.interval_selector = ctk.CTkSegmentedButton(
            self,
            values=["minute", "hour", "day"],
            command=self.on_interval_change,
            variable=self.interval_var,
            fg_color=COLORS["card_bg"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["card_bg"],
            unselected_hover_color=COLORS["border"],
            text_color=COLORS["text_body"],
        )
        self.interval_selector.pack(pady=(10, 10), anchor="w")

        # --- Main Time Graph Card ---
        self.time_fig = Figure(figsize=(6, 4), dpi=100)
        self.time_ax = self.time_fig.add_subplot(111)
        self.time_annot = self.time_ax.annotate(
            "",
            xy=(0, 0),
            xytext=(20, 20),
            textcoords="offset points",
            bbox=dict(
                boxstyle="round", fc=COLORS["card_bg"], ec=COLORS["border"], alpha=0.9
            ),
            arrowprops=dict(arrowstyle="->"),
        )
        self.time_annot.set_visible(False)

        time_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=20,
        )
        time_card.pack(fill="x", pady=(0, 20))

        self.time_canvas = FigureCanvasTkAgg(self.time_fig, master=time_card)
        self.time_canvas.get_tk_widget().pack(
            expand=True, fill="both", padx=10, pady=10
        )

        # --- Distribution Graph Card ---
        self.dist_fig = Figure(figsize=(6, 4), dpi=100)
        self.dist_ax = self.dist_fig.add_subplot(111)

        dist_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=20,
        )
        dist_card.pack(fill="x", pady=(0, 20))

        self.dist_canvas = FigureCanvasTkAgg(self.dist_fig, master=dist_card)
        self.dist_canvas.get_tk_widget().pack(
            expand=True, fill="both", padx=10, pady=10
        )

        # --- Weekly Usage Graph Card ---
        self.weekly_fig = Figure(figsize=(6, 4), dpi=100)
        self.weekly_ax = self.weekly_fig.add_subplot(111)

        weekly_card = ctk.CTkFrame(
            self,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=20,
        )
        weekly_card.pack(fill="x", pady=(0, 20))

        self.weekly_canvas = FigureCanvasTkAgg(self.weekly_fig, master=weekly_card)
        self.weekly_canvas.get_tk_widget().pack(
            expand=True, fill="both", padx=10, pady=10
        )

        # Connect events
        self.time_canvas.mpl_connect("motion_notify_event", self.on_motion_time)
        self.time_canvas.mpl_connect("button_press_event", self.on_press)
        self.time_canvas.mpl_connect("button_release_event", self.on_release)
        self.time_canvas.mpl_connect("scroll_event", self.on_scroll_time)

        self.weekly_canvas.mpl_connect("motion_notify_event", self.on_motion_weekly)
        self.weekly_canvas.mpl_connect("button_press_event", self.on_press)
        self.weekly_canvas.mpl_connect("button_release_event", self.on_release)
        self.weekly_canvas.mpl_connect("scroll_event", self.on_scroll_weekly)

        self.doughnut_canvas.mpl_connect("motion_notify_event", self.hover_doughnut)

        self._drag_data = None

        # Enable scrolling on the frame
        enable_scroll_propagation(self, self)

    def create_stat_card(self, master, title, value, row, col):
        card = ctk.CTkFrame(
            master,
            fg_color=COLORS["card_bg"],
            border_width=1,
            border_color=COLORS["border"],
            corner_radius=15,
        )
        card.grid(row=row, column=col, padx=5, pady=5, sticky="ew")

        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color=COLORS["text_body"],
        ).pack(pady=(10, 0))

        val_label = ctk.CTkLabel(
            card,
            text=value,
            font=ctk.CTkFont(family=FONT_FAMILY, size=24, weight="bold"),
            text_color=COLORS["accent"],
        )
        val_label.pack(pady=(0, 10))

        return val_label

    def on_interval_change(self, value):
        self.refresh_time_graph()

    def refresh_dashboard(self):
        stats = self.controller.db.get_stats(
            threshold=self.controller.settings["threshold"]
        )

        # Update cards
        self.total_hours_card.configure(text=f"{stats['total_hours']:.1f}h")
        self.improvements_card.configure(text=f"{stats['improvements']}")
        self.good_hours_card.configure(text=f"{stats['good_hours']:.1f}h")
        self.bad_hours_card.configure(text=f"{stats['bad_hours']:.1f}h")

        self.refresh_doughnut(stats["avg_score"], stats["frequency_data"])
        self.refresh_time_graph()
        self.refresh_dist_graph(stats["frequency_data"])
        self.refresh_weekly_graph(stats["weekly_usage"])

    def get_score_color(self, score):
        """Returns a color on a scale from red (0) to blue (100)."""
        # Linear interpolation between red (#DC2626) and blue (#3B82F6)
        r1, g1, b1 = 220, 38, 38  # Red
        r2, g2, b2 = 59, 130, 246  # Blue

        f = max(0, min(100, score)) / 100.0
        r = int(r1 + (r2 - r1) * f)
        g = int(g1 + (g2 - g1) * f)
        b = int(b1 + (b2 - b1) * f)
        return f"#{r:02x}{g:02x}{b:02x}"

    def refresh_doughnut(self, avg_score, frequency_data):
        self.doughnut_ax.clear()
        self.doughnut_fig.patch.set_facecolor(COLORS["card_bg"])

        # Re-add annotation as it was cleared by ax.clear()
        self.doughnut_annot = self.doughnut_ax.annotate(
            "",
            xy=(0, 0),
            xytext=(20, 20),
            textcoords="offset points",
            bbox=dict(
                boxstyle="round", fc=COLORS["card_bg"], ec=COLORS["border"], alpha=0.9
            ),
            arrowprops=dict(arrowstyle="->"),
        )
        self.doughnut_annot.set_visible(False)

        if not frequency_data:
            self.doughnut_ax.text(
                0,
                0,
                "No data",
                ha="center",
                va="center",
                fontweight="bold",
                color=COLORS["text_body"],
            )
        else:
            # Aggregate frequency data into 20% chunks
            # chunks: (0-20, 20-40, 40-60, 60-80, 80-100)
            chunk_hours = [0.0] * 5
            chunk_ranges = [(0, 20), (20, 40), (40, 60), (60, 80), (80, 100)]

            for bucket, hours in frequency_data:
                for i, (low, high) in enumerate(chunk_ranges):
                    if low <= bucket < high or (high == 100 and bucket == 100):
                        chunk_hours[i] += hours
                        break

            labels = [f"{low}-{high}%" for low, high in chunk_ranges]
            colors = [
                self.get_score_color((low + high) / 2) for low, high in chunk_ranges
            ]

            # Create doughnut showing distribution
            self.doughnut_wedges, _ = self.doughnut_ax.pie(
                chunk_hours,
                colors=colors,
                startangle=90,
                counterclock=False,
                wedgeprops=dict(width=0.3, edgecolor="white"),
            )

            self.doughnut_data = []
            total_hours = sum(chunk_hours)
            for i in range(5):
                percentage = (
                    (chunk_hours[i] / total_hours * 100) if total_hours > 0 else 0
                )
                self.doughnut_data.append(
                    {
                        "range": labels[i],
                        "hours": chunk_hours[i],
                        "percentage": percentage,
                    }
                )

        # Add average score text in the middle
        avg_color = self.get_score_color(avg_score)
        self.doughnut_ax.text(
            0,
            0,
            f"{avg_score:.0f}%",
            horizontalalignment="center",
            verticalalignment="center",
            fontsize=24,
            fontweight="bold",
            color=avg_color,
        )

        self.doughnut_ax.set_title(
            "Score Distribution", color=COLORS["text_body"], pad=10, fontweight="bold"
        )
        self.doughnut_canvas.draw()

    def refresh_time_graph(self):
        interval = self.interval_var.get()
        scores = self.controller.db.get_scores(interval=interval)

        self.time_ax.clear()
        if not scores:
            self.time_ax.text(
                0.5,
                0.5,
                "No data available yet.",
                horizontalalignment="center",
                verticalalignment="center",
                transform=self.time_ax.transAxes,
            )
            self.time_canvas.draw()
            return

        # Prepare Data
        scores.reverse()
        times = [mdates.datestr2num(ts) for _, _, ts, _ in scores]
        scores_vals = [score for _, score, _, _ in scores]

        self.time_bar_width = 0.0005
        if interval == "hour":
            self.time_bar_width = 0.03
        elif interval == "day":
            self.time_bar_width = 0.7

        self.time_ax.bar(
            times,
            scores_vals,
            width=self.time_bar_width,
            color=COLORS["accent"],
            alpha=0.8,
        )

        # Styling
        self.time_fig.patch.set_facecolor(COLORS["card_bg"])
        self.time_ax.set_facecolor(COLORS["card_bg"])
        self.time_ax.set_title(
            "Posture Score Over Time",
            fontsize=14,
            fontweight="bold",
            color=COLORS["button_text"],
        )
        self.time_ax.set_ylabel("Score (%)", color=COLORS["text_body"])
        self.time_ax.set_ylim(0, 105)
        self.time_ax.grid(True, axis="y", linestyle="--", alpha=0.3)

        if interval == "minute":
            self.time_ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        elif interval == "hour":
            self.time_ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
        else:
            self.time_ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
            self.time_ax.xaxis.set_major_locator(mdates.DayLocator())
        self.time_fig.autofmt_xdate(rotation=45)

        # Set limit to show recent data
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

        self.time_canvas.draw()
        self.time_xdata = times
        self.time_ydata = scores_vals

    def refresh_dist_graph(self, frequency_data):
        self.dist_ax.clear()
        if not frequency_data:
            self.dist_ax.text(
                0.5,
                0.5,
                "No distribution data.",
                horizontalalignment="center",
                verticalalignment="center",
                transform=self.dist_ax.transAxes,
            )
            self.dist_canvas.draw()
            return

        buckets = [d[0] for d in frequency_data]
        hours = [d[1] for d in frequency_data]

        # Use color scale from red to blue
        colors = [self.get_score_color(b) for b in buckets]

        self.dist_ax.bar(
            buckets,
            hours,
            width=4.5,
            color=colors,
            edgecolor=COLORS["border"],
            linewidth=0.5,
        )

        # Styling
        self.dist_fig.patch.set_facecolor(COLORS["card_bg"])
        self.dist_ax.set_facecolor(COLORS["card_bg"])
        self.dist_ax.set_title(
            "Score Distribution (Frequency)",
            fontsize=14,
            fontweight="bold",
            color=COLORS["button_text"],
        )
        self.dist_ax.set_xlabel("Score (%)", color=COLORS["text_body"])
        self.dist_ax.set_ylabel("Frequency (Hours)", color=COLORS["text_body"])
        self.dist_ax.set_xlim(0, 100)
        self.dist_ax.grid(True, axis="y", linestyle="--", alpha=0.3)

        # Add threshold line
        threshold = self.controller.settings["threshold"]
        self.dist_ax.axvline(
            x=threshold,
            color=COLORS["danger_text"],
            linestyle="--",
            linewidth=2,
            label=f"Threshold ({threshold}%)",
        )
        self.dist_ax.legend(loc="upper right", frameon=False, fontsize="small")

        self.dist_canvas.draw()

    def refresh_weekly_graph(self, weekly_usage):
        self.weekly_ax.clear()
        if not weekly_usage:
            self.weekly_ax.text(
                0.5,
                0.5,
                "No usage data yet.",
                horizontalalignment="center",
                verticalalignment="center",
                transform=self.weekly_ax.transAxes,
            )
            self.weekly_canvas.draw()
            return

        days = [d[0] for d in weekly_usage]
        hours = [d[1] for d in weekly_usage]
        dates = [mdates.datestr2num(d) for d in days]

        self.weekly_ax.bar(dates, hours, width=0.7, color=COLORS["accent"], alpha=0.8)

        # Styling
        self.weekly_fig.patch.set_facecolor(COLORS["card_bg"])
        self.weekly_ax.set_facecolor(COLORS["card_bg"])
        self.weekly_ax.set_title(
            "Daily Usage (Hours)",
            fontsize=14,
            fontweight="bold",
            color=COLORS["button_text"],
        )
        self.weekly_ax.set_ylabel("Hours", color=COLORS["text_body"])

        # Formatting x-axis to show Day and Month
        self.weekly_ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
        self.weekly_ax.xaxis.set_major_locator(mdates.DayLocator())
        self.weekly_fig.autofmt_xdate(rotation=45)

        self.weekly_ax.grid(True, axis="y", linestyle="--", alpha=0.3)

        # Set limit to show last 7 days by default, but allow scrolling
        if len(dates) > 7:
            self.weekly_ax.set_xlim(dates[-7] - 0.5, dates[-1] + 0.5)
        elif len(dates) > 0:
            self.weekly_ax.set_xlim(dates[0] - 0.5, dates[-1] + 0.5)

        self.weekly_canvas.draw()

    def on_press(self, event):
        if event.inaxes in [self.time_ax, self.weekly_ax]:
            self._drag_data = {
                "x": event.x,
                "xlim": event.inaxes.get_xlim(),
                "ax": event.inaxes,
            }

    def on_release(self, event):
        self._drag_data = None

    def on_motion_time(self, event):
        if self._drag_data and self._drag_data["ax"] == self.time_ax:
            self.handle_drag(event)
            # Hide annotation while dragging
            if self.time_annot.get_visible():
                self.time_annot.set_visible(False)
                self.time_canvas.draw_idle()
        else:
            self.hover_time(event)

    def on_motion_weekly(self, event):
        if self._drag_data and self._drag_data["ax"] == self.weekly_ax:
            self.handle_drag(event)

    def handle_drag(self, event):
        if not self._drag_data or event.x is None:
            return

        ax = self._drag_data["ax"]
        dx_pixels = event.x - self._drag_data["x"]

        # Display width of the axis
        bbox = ax.get_window_extent()
        width_pixels = bbox.width
        if width_pixels == 0:
            return

        orig_xlim = self._drag_data["xlim"]
        dx_data = dx_pixels * (orig_xlim[1] - orig_xlim[0]) / width_pixels

        ax.set_xlim(orig_xlim[0] - dx_data, orig_xlim[1] - dx_data)
        ax.figure.canvas.draw_idle()

    def on_scroll_weekly(self, event):
        if event.inaxes != self.weekly_ax:
            return
        cur_xlim = self.weekly_ax.get_xlim()
        range_x = cur_xlim[1] - cur_xlim[0]
        shift = -range_x * 0.2 if event.button == "up" else range_x * 0.2
        new_xlim = [cur_xlim[0] + shift, cur_xlim[1] + shift]
        self.weekly_ax.set_xlim(new_xlim)
        self.weekly_canvas.draw_idle()

    def on_scroll_time(self, event):
        if event.inaxes != self.time_ax:
            return
        cur_xlim = self.time_ax.get_xlim()
        range_x = cur_xlim[1] - cur_xlim[0]
        shift = -range_x * 0.2 if event.button == "up" else range_x * 0.2
        new_xlim = [cur_xlim[0] + shift, cur_xlim[1] + shift]
        self.time_ax.set_xlim(new_xlim)
        self.time_canvas.draw_idle()

    def hover_time(self, event):
        if event.inaxes == self.time_ax:
            if hasattr(self, "time_xdata") and len(self.time_xdata) > 0:
                idx = np.argmin(np.abs(np.array(self.time_xdata) - event.xdata))
                if np.abs(self.time_xdata[idx] - event.xdata) < self.time_bar_width:
                    x, y = self.time_xdata[idx], self.time_ydata[idx]
                    self.time_annot.xy = (x, y)
                    interval = self.interval_var.get()
                    if interval == "minute":
                        time_str = mdates.num2date(x).strftime("%H:%M:%S")
                    elif interval == "hour":
                        time_str = mdates.num2date(x).strftime("%m-%d %H:%M")
                    else:
                        time_str = mdates.num2date(x).strftime("%Y-%m-%d")
                    self.time_annot.set_text(f"Score: {y:.1f}\n{time_str}")
                    self.time_annot.set_visible(True)
                    self.time_canvas.draw_idle()
                    return
        if self.time_annot.get_visible():
            self.time_annot.set_visible(False)
            self.time_canvas.draw_idle()

    def hover_doughnut(self, event):
        if event.inaxes == self.doughnut_ax:
            if hasattr(self, "doughnut_wedges"):
                for i, wedge in enumerate(self.doughnut_wedges):
                    cont, _ = wedge.contains(event)
                    if cont:
                        data = self.doughnut_data[i]
                        self.doughnut_annot.xy = (event.xdata, event.ydata)
                        self.doughnut_annot.set_text(
                            f"{data['range']}\n{data['hours']:.1f}h ({data['percentage']:.1f}%)"
                        )
                        self.doughnut_annot.set_visible(True)
                        self.doughnut_canvas.draw_idle()
                        return
        if hasattr(self, "doughnut_annot") and self.doughnut_annot.get_visible():
            self.doughnut_annot.set_visible(False)
            self.doughnut_canvas.draw_idle()
