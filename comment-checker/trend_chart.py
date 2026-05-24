import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from typing import Dict, List, Optional

from config import TREND_WINDOW_WIDTH, TREND_WINDOW_HEIGHT, TREND_DAYS
from database import HistoryDatabase, AnalysisRecord
from scorer import ScoreCalculator


class TrendChart:
    def __init__(self):
        self.db = HistoryDatabase()
        self.scorer = ScoreCalculator()
        self.window: Optional[tk.Tk] = None
        self.canvas: Optional[tk.Canvas] = None
        self.width = TREND_WINDOW_WIDTH
        self.height = TREND_WINDOW_HEIGHT
        self.padding = {'top': 60, 'bottom': 80, 'left': 70, 'right': 30}

    def show(self):
        if self.window is not None and tk.Toplevel.winfo_exists(self.window):
            self.window.lift()
            self.window.focus_force()
            return

        self.window = tk.Tk()
        self.window.title("代码注释规范 - 历史趋势图")
        self.window.geometry(f"{self.width}x{self.height}")
        self.window.configure(bg="#f5f5f5")

        self._create_toolbar()
        self._create_chart_area()
        self._refresh_chart()

        self.window.protocol("WM_DELETE_WINDOW", self._on_close)
        self.window.mainloop()

    def _create_toolbar(self):
        toolbar = tk.Frame(self.window, bg="#e0e0e0", height=50)
        toolbar.pack(fill=tk.X, side=tk.TOP)

        tk.Label(
            toolbar,
            text="显示天数:",
            bg="#e0e0e0",
            font=("Helvetica", 12)
        ).pack(side=tk.LEFT, padx=10, pady=10)

        self.days_var = tk.StringVar(value=str(TREND_DAYS))
        days_combo = ttk.Combobox(
            toolbar,
            textvariable=self.days_var,
            values=["7", "14", "30"],
            width=5,
            state="readonly"
        )
        days_combo.pack(side=tk.LEFT, pady=10)
        days_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_chart())

        tk.Button(
            toolbar,
            text="刷新",
            command=self._refresh_chart,
            font=("Helvetica", 11),
            bg="#2196F3",
            fg="white",
            relief=tk.FLAT,
            padx=15
        ).pack(side=tk.LEFT, padx=10, pady=10)

        self.avg_label = tk.Label(
            toolbar,
            text="",
            bg="#e0e0e0",
            font=("Helvetica", 11, "bold")
        )
        self.avg_label.pack(side=tk.RIGHT, padx=15)

    def _create_chart_area(self):
        chart_frame = tk.Frame(self.window, bg="#f5f5f5")
        chart_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.canvas = tk.Canvas(
            chart_frame,
            bg="white",
            highlightthickness=1,
            highlightbackground="#ddd"
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.bind("<Configure>", lambda e: self._refresh_chart())

    def _refresh_chart(self):
        if self.canvas is None:
            return

        try:
            days = int(self.days_var.get())
        except ValueError:
            days = TREND_DAYS

        trend_data = self.db.get_score_trend_data(days)

        self.canvas.delete("all")

        if not trend_data["dates"]:
            self._draw_empty_chart()
            return

        self._draw_chart(trend_data)

        if self.avg_label:
            avg_score = sum(trend_data["scores"]) / len(trend_data["scores"])
            grade = self.scorer.get_score_grade(avg_score)
            self.avg_label.config(
                text=f"平均分: {avg_score:.1f} ({grade})",
                fg=self.scorer.get_score_color(avg_score)
            )

    def _draw_empty_chart(self):
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()

        self.canvas.create_text(
            w // 2, h // 2,
            text="暂无历史数据\n请先进行代码分析",
            font=("Helvetica", 16),
            fill="#999"
        )

    def _draw_chart(self, data: Dict):
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()

        if w < 100 or h < 100:
            return

        p = self.padding
        chart_w = w - p['left'] - p['right']
        chart_h = h - p['top'] - p['bottom']

        scores = data["scores"]
        dates = data["dates"]
        comment_ratios = [r * 100 for r in data["comment_ratios"]]

        min_score = min(min(scores), 0)
        max_score = max(max(scores), 100)
        score_range = max_score - min_score if max_score != min_score else 1

        self._draw_grid(p, chart_w, chart_h, min_score, max_score)
        self._draw_score_line(p, chart_w, chart_h, dates, scores, min_score, score_range, "#2196F3", "综合评分")
        self._draw_comment_ratio_line(p, chart_w, chart_h, dates, comment_ratios, "#4CAF50", "注释比例(%)")
        self._draw_data_points(p, chart_w, chart_h, dates, scores, min_score, score_range, data["records"])
        self._draw_legend(p, chart_w)

    def _draw_grid(self, p: Dict, chart_w: int, chart_h: int, min_score: float, max_score: float):
        for i in range(5):
            y = p['top'] + (chart_h * i / 4)
            score = max_score - (max_score - min_score) * i / 4

            self.canvas.create_line(
                p['left'], y, p['left'] + chart_w, y,
                fill="#e0e0e0", dash=(2, 2)
            )

            self.canvas.create_text(
                p['left'] - 10, y,
                text=f"{score:.0f}",
                font=("Helvetica", 10),
                fill="#666",
                anchor="e"
            )

    def _draw_score_line(self, p: Dict, chart_w: int, chart_h: int,
                         dates: List, scores: List, min_score: float, score_range: float,
                         color: str, label: str):
        if len(dates) < 2:
            return

        points = []
        for i, (date, score) in enumerate(zip(dates, scores)):
            x = p['left'] + (chart_w * i / max(len(dates) - 1, 1))
            y = p['top'] + chart_h - ((score - min_score) / score_range) * chart_h
            points.extend([x, y])

        self.canvas.create_line(*points, fill=color, width=3, smooth=True)

    def _draw_comment_ratio_line(self, p: Dict, chart_w: int, chart_h: int,
                                  dates: List, ratios: List, color: str, label: str):
        if len(dates) < 2:
            return

        points = []
        for i, (date, ratio) in enumerate(zip(dates, ratios)):
            x = p['left'] + (chart_w * i / max(len(dates) - 1, 1))
            y = p['top'] + chart_h - (ratio / 100) * chart_h * 0.5
            points.extend([x, y])

        self.canvas.create_line(*points, fill=color, width=2, dash=(5, 3), smooth=True)

    def _draw_data_points(self, p: Dict, chart_w: int, chart_h: int,
                           dates: List, scores: List, min_score: float, score_range: float,
                           records: List[AnalysisRecord]):
        for i, (date, score, record) in enumerate(zip(dates, scores, records)):
            x = p['left'] + (chart_w * i / max(len(dates) - 1, 1))
            y = p['top'] + chart_h - ((score - min_score) / score_range) * chart_h

            color = self.scorer.get_score_color(score)
            r = 6

            self.canvas.create_oval(x - r, y - r, x + r, y + r, fill=color, outline="white", width=2)

            if i % max(1, len(dates) // 7) == 0 or i == len(dates) - 1:
                display_date = date[5:] if len(date) > 5 else date
                self.canvas.create_text(
                    x, p['top'] + chart_h + 20,
                    text=display_date,
                    font=("Helvetica", 9),
                    fill="#666"
                )

            self._create_tooltip(x, y, score, record)

    def _create_tooltip(self, x: float, y: float, score: float, record: AnalysisRecord):
        item = self.canvas.create_oval(x - 10, y - 10, x + 10, y + 10, fill="", outline="")

        def on_enter(event):
            grade = self.scorer.get_score_grade(score)
            tooltip_text = (
                f"日期: {record.date}\n"
                f"评分: {score:.1f} ({grade})\n"
                f"注释比例: {record.overall_comment_ratio:.1%}\n"
                f"关键词数: {record.keyword_count}\n"
                f"提交: {record.commit_hash[:8]}\n"
                f"{record.commit_message[:30]}"
            )

            tooltip = tk.Toplevel(self.window)
            tooltip.wm_overrideredirect(True)
            tooltip.geometry(f"+{event.x_root + 10}+{event.y_root - 60}")

            tk.Label(
                tooltip,
                text=tooltip_text,
                justify=tk.LEFT,
                background="#333",
                foreground="white",
                font=("Helvetica", 10),
                padx=10,
                pady=5
            ).pack()

            self._current_tooltip = tooltip

        def on_leave(event):
            if hasattr(self, '_current_tooltip') and self._current_tooltip:
                self._current_tooltip.destroy()
                self._current_tooltip = None

        self.canvas.tag_bind(item, "<Enter>", on_enter)
        self.canvas.tag_bind(item, "<Leave>", on_leave)

    def _draw_legend(self, p: Dict, chart_w: int):
        legend_y = p['top'] + 10
        items = [
            ("#2196F3", "综合评分", "solid"),
            ("#4CAF50", "注释比例(%)", "dashed"),
        ]

        for i, (color, label, style) in enumerate(items):
            x = p['left'] + 10 + i * 120
            y = legend_y

            if style == "solid":
                self.canvas.create_line(x, y, x + 20, y, fill=color, width=3)
            else:
                self.canvas.create_line(x, y, x + 20, y, fill=color, width=2, dash=(5, 3))

            self.canvas.create_text(
                x + 25, y,
                text=label,
                font=("Helvetica", 10),
                fill="#333",
                anchor="w"
            )

    def _on_close(self):
        if self.window:
            self.window.destroy()
            self.window = None


def show_trend_chart():
    chart = TrendChart()
    chart.show()


if __name__ == "__main__":
    show_trend_chart()
