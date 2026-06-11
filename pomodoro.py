#!/usr/bin/env python3
"""
番茄钟 - Pomodoro Timer
Sky-blue themed desktop Pomodoro timer with rounded buttons & airplane notifications.
No external dependencies required.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
from datetime import datetime
from enum import Enum

# ── Paths ──────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")
HISTORY_FILE = os.path.join(BASE_DIR, "history.json")
TASKS_FILE = os.path.join(BASE_DIR, "tasks.json")

DEFAULTS = {
    "work_duration": 25,
    "short_break": 5,
    "long_break": 15,
    "long_break_interval": 4,
    "auto_switch": True,
}

# ── Sky-Blue Color Palette ─────────────────────────────
class CLR:
    BG         = "#E3F2FD"   # light sky blue
    CARD       = "#FFFFFF"   # white cards
    TEXT       = "#1A237E"   # dark indigo
    MUTED      = "#78909C"   # blue-grey

    CYAN       = "#26C6DA"   # primary accent
    CYAN_DARK  = "#00ACC1"
    PURPLE     = "#AB47BC"   # secondary accent
    PURPLE_DARK = "#8E24AA"
    GRAY       = "#90A4AE"   # neutral
    GRAY_DARK  = "#78909C"

    RING_WORK   = "#00BCD4"   # cyan ring
    RING_SHORT  = "#AB47BC"   # purple ring
    RING_LONG   = "#5C6BC0"   # indigo ring
    RING_BG     = "#BBDEFB"   # light blue ring bg

    DOT_DONE    = "#26C6DA"
    DOT_EMPTY   = "#E0E0E0"

    BTN_DANGER  = "#EF5350"   # for clear-history button


class Mode(Enum):
    WORK        = "工作中"
    SHORT_BREAK = "短休息"
    LONG_BREAK  = "长休息"


# ── Rounded Button (Canvas-based) ──────────────────────

class RoundedButton(tk.Canvas):
    """A Canvas-based button with fully rounded ends (pill shape)."""

    def __init__(self, parent, text, bg, fg="white", font=("Microsoft YaHei", 11),
                 command=None, height=40, *, state="normal"):
        super().__init__(parent, height=height, bg=parent.cget("bg"),
                         highlightthickness=0, cursor="hand2")
        self._btn_text   = text
        self._btn_bg     = bg
        self._btn_fg     = fg
        self._btn_font   = font
        self._btn_cmd    = command
        self._btn_state  = state
        self._btn_height = height

        self.bind("<Configure>", self._redraw)
        self.bind("<Enter>",    self._on_enter)
        self.bind("<Leave>",    self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _redraw(self, event=None):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 6 or h < 6:
            return
        r = h / 2  # pill radius

        bg = self._btn_bg
        if self._btn_state == "disabled":
            bg = "#B0BEC5"

        # Rounded pill shape
        pts = [r, 0, w - r, 0, w - r, h, r, h]
        self.create_polygon(pts, fill=bg, outline="", smooth=True)
        self.create_oval(0, 0, 2 * r, h, fill=bg, outline="")
        self.create_oval(w - 2 * r, 0, w, h, fill=bg, outline="")

        fg = "#CFD8DC" if self._btn_state == "disabled" else self._btn_fg
        self.create_text(w / 2, h / 2, text=self._btn_text,
                         font=self._btn_font, fill=fg)

    def _on_enter(self, event):
        if self._btn_state != "disabled":
            self.config(cursor="hand2")

    def _on_leave(self, event):
        pass

    def _on_click(self, event):
        if self._btn_state == "disabled":
            return
        if self._btn_cmd:
            self._btn_cmd()

    def config_state(self, state):
        self._btn_state = state
        self._redraw()


# ── Data Managers ──────────────────────────────────────

class _JSONStore:
    def __init__(self, path, defaults):
        self.path = path
        self.defaults = defaults
        self.data = self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                result = dict(self.defaults)
                result.update(loaded)
                return result
        except (FileNotFoundError, json.JSONDecodeError):
            return dict(self.defaults)

    def save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)


class Settings(_JSONStore):
    def __init__(self):
        super().__init__(SETTINGS_FILE, DEFAULTS)

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value
        self.save()


class History(_JSONStore):
    def __init__(self):
        super().__init__(HISTORY_FILE, {"entries": []})

    def add(self, mode, duration_min, completed):
        self.data["entries"].insert(0, {
            "mode": mode,
            "duration": duration_min,
            "completed": completed,
            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        if len(self.data["entries"]) > 100:
            self.data["entries"] = self.data["entries"][:100]
        self.save()

    def get_all(self):
        return self.data["entries"]

    def clear(self):
        self.data["entries"] = []
        self.save()


class TaskStore(_JSONStore):
    def __init__(self):
        super().__init__(TASKS_FILE, {"tasks": []})

    def add(self, text):
        self.data["tasks"].append({"text": text, "done": False})
        self.save()

    def toggle(self, index):
        if 0 <= index < len(self.data["tasks"]):
            self.data["tasks"][index]["done"] = not self.data["tasks"][index]["done"]
            self.save()

    def remove(self, index):
        if 0 <= index < len(self.data["tasks"]):
            del self.data["tasks"][index]
            self.save()

    def get_all(self):
        return self.data["tasks"]


# ── Main Application ───────────────────────────────────

class PomodoroApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("番茄钟")
        self.geometry("460x680")
        self.minsize(400, 600)
        self.configure(bg=CLR.BG)

        # Data
        self.settings = Settings()
        self.history = History()
        self.task_store = TaskStore()

        # Timer state
        self.mode = Mode.WORK
        self.remaining = self.settings["work_duration"] * 60
        self.total_seconds = self.remaining
        self.running = False
        self.session_count = 0
        self._after_id = None

        self._build_ui()

    # ── UI Construction ────────────────────────────────

    def _build_ui(self):
        # Top title
        tk.Label(
            self, text="🍅 番茄钟", font=("Microsoft YaHei", 20, "bold"),
            bg=CLR.BG, fg=CLR.TEXT,
        ).pack(pady=(24, 12))

        self._build_timer_card()
        self._build_controls()
        self._build_dots()
        self._build_notebook()

    def _build_timer_card(self):
        card = tk.Frame(self, bg=CLR.CARD, highlightthickness=0)
        card.pack(pady=(0, 12))

        self.canvas = tk.Canvas(
            card, width=260, height=260, bg=CLR.CARD, highlightthickness=0,
        )
        self.canvas.pack(pady=(20, 0))

        self.mode_label = tk.Label(
            card, text=f"{self.mode.value}  #1",
            font=("Microsoft YaHei", 11), bg=CLR.CARD, fg=CLR.MUTED,
        )
        self.mode_label.pack(pady=(0, 20))

        self._draw_ring(1.0)

    def _build_controls(self):
        ctrl = tk.Frame(self, bg=CLR.BG)
        ctrl.pack(pady=(0, 8))

        self.btn_start = RoundedButton(
            ctrl, text="▶  开始", bg=CLR.CYAN, fg="white",
            font=("Microsoft YaHei", 11, "bold"), command=self._start,
        )
        self.btn_start.pack(side="left", padx=6)

        self.btn_pause = RoundedButton(
            ctrl, text="⏸  暂停", bg=CLR.PURPLE, fg="white",
            font=("Microsoft YaHei", 11, "bold"), command=self._pause,
        )
        self.btn_pause.pack(side="left", padx=6)

        self.btn_reset = RoundedButton(
            ctrl, text="↺  重置", bg=CLR.GRAY, fg="white",
            font=("Microsoft YaHei", 11, "bold"), command=self._reset,
        )
        self.btn_reset.pack(side="left", padx=6)

        # Disable pause initially
        self.btn_pause.config_state("disabled")

    def _build_dots(self):
        self.dots_frame = tk.Frame(self, bg=CLR.BG)
        self.dots_frame.pack(pady=(0, 8))
        self._refresh_dots()

    def _refresh_dots(self):
        for w in self.dots_frame.winfo_children():
            w.destroy()

        interval = self.settings["long_break_interval"]
        for i in range(interval):
            color = CLR.DOT_DONE if i < self.session_count else CLR.DOT_EMPTY
            dot = tk.Canvas(
                self.dots_frame, width=16, height=16,
                bg=CLR.BG, highlightthickness=0,
            )
            dot.create_oval(2, 2, 14, 14, fill=color, outline="")
            dot.pack(side="left", padx=4)

    def _build_notebook(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background=CLR.BG, borderwidth=0)
        style.configure("TNotebook.Tab", padding=[18, 6], font=("Microsoft YaHei", 10))
        style.map("TNotebook.Tab",
                  background=[("selected", CLR.CARD)],
                  foreground=[("selected", CLR.TEXT)])

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        self.task_tab     = self._build_task_tab(nb)
        self.history_tab  = self._build_history_tab(nb)
        self.settings_tab = self._build_settings_tab(nb)

        nb.add(self.task_tab,     text="  任务列表  ")
        nb.add(self.history_tab,  text="  历史记录  ")
        nb.add(self.settings_tab, text="  设置  ")

    # ── Task Tab ───────────────────────────────────────

    def _build_task_tab(self, parent):
        frame = tk.Frame(parent, bg=CLR.CARD)
        frame.pack(fill="both", expand=True, padx=1, pady=1)

        top = tk.Frame(frame, bg=CLR.CARD)
        top.pack(fill="x", padx=12, pady=12)

        self.task_entry = tk.Entry(
            top, font=("Microsoft YaHei", 10), relief="solid", bd=1,
        )
        self.task_entry.pack(side="left", fill="x", expand=True, ipady=5)
        self.task_entry.bind("<Return>", lambda e: self._add_task())

        add_btn = RoundedButton(
            top, text="+ 添加", bg=CLR.CYAN, fg="white",
            font=("Microsoft YaHei", 9), command=self._add_task, height=34,
        )
        add_btn.pack(side="left", padx=(10, 0))

        list_frame = tk.Frame(frame, bg=CLR.CARD)
        list_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.tc = tk.Canvas(list_frame, bg=CLR.CARD, highlightthickness=0)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.tc.yview)
        self.task_list = tk.Frame(self.tc, bg=CLR.CARD)

        self.task_list.bind("<Configure>",
            lambda e: self.tc.configure(scrollregion=self.tc.bbox("all")))
        self._task_inner = self.tc.create_window(
            (0, 0), window=self.task_list, anchor="nw")
        self.tc.bind("<Configure>",
            lambda e: self.tc.itemconfig(self._task_inner, width=e.width))
        self.tc.configure(yscrollcommand=scrollbar.set)

        self.tc.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tc.bind("<Enter>",
            lambda e: self.tc.bind_all("<MouseWheel>",
                lambda ev: self.tc.yview_scroll(int(-1 * (ev.delta / 120)), "units")))
        self.tc.bind("<Leave>",
            lambda e: self.tc.unbind_all("<MouseWheel>"))

        self._refresh_task_list()
        return frame

    def _add_task(self):
        text = self.task_entry.get().strip()
        if text:
            self.task_store.add(text)
            self.task_entry.delete(0, "end")
            self._refresh_task_list()

    def _toggle_task(self, idx):
        self.task_store.toggle(idx)
        self._refresh_task_list()

    def _delete_task(self, idx):
        self.task_store.remove(idx)
        self._refresh_task_list()

    def _refresh_task_list(self):
        for w in self.task_list.winfo_children():
            w.destroy()

        tasks = self.task_store.get_all()
        if not tasks:
            tk.Label(
                self.task_list, text="暂无任务，添加一个吧",
                font=("Microsoft YaHei", 10), bg=CLR.CARD, fg=CLR.MUTED,
            ).pack(pady=24)
            return

        for i, t in enumerate(tasks):
            row = tk.Frame(self.task_list, bg=CLR.CARD)
            row.pack(fill="x", pady=2)

            chk_var = tk.BooleanVar(value=t["done"])
            tk.Checkbutton(
                row, text="", variable=chk_var,
                bg=CLR.CARD, activebackground=CLR.CARD,
                command=lambda idx=i: self._toggle_task(idx),
            ).pack(side="left")

            fstyle = ("Microsoft YaHei", 10, "overstrike") if t["done"] else ("Microsoft YaHei", 10)
            fcolor = CLR.MUTED if t["done"] else CLR.TEXT
            tk.Label(
                row, text=t["text"], font=fstyle, bg=CLR.CARD, fg=fcolor, anchor="w",
            ).pack(side="left", fill="x", expand=True)

            tk.Button(
                row, text="✕", font=("Microsoft YaHei", 9),
                bg=CLR.CARD, fg=CLR.MUTED, relief="flat",
                cursor="hand2", activebackground=CLR.CARD,
                command=lambda idx=i: self._delete_task(idx),
            ).pack(side="right")

    # ── History Tab ────────────────────────────────────

    def _build_history_tab(self, parent):
        frame = tk.Frame(parent, bg=CLR.CARD)
        frame.pack(fill="both", expand=True, padx=1, pady=1)

        toolbar = tk.Frame(frame, bg=CLR.CARD)
        toolbar.pack(fill="x", padx=12, pady=12)

        tk.Label(
            toolbar, text="最近完成的番茄钟",
            font=("Microsoft YaHei", 10, "bold"), bg=CLR.CARD, fg=CLR.TEXT,
        ).pack(side="left")

        clear_btn = RoundedButton(
            toolbar, text="清空记录", bg=CLR.BTN_DANGER, fg="white",
            font=("Microsoft YaHei", 9), command=self._clear_history, height=32,
        )
        clear_btn.pack(side="right")

        columns = ("time", "mode", "duration", "status")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        self.tree.heading("time", text="时间")
        self.tree.heading("mode", text="类型")
        self.tree.heading("duration", text="时长")
        self.tree.heading("status", text="状态")
        self.tree.column("time", width=130, anchor="center")
        self.tree.column("mode", width=85, anchor="center")
        self.tree.column("duration", width=70, anchor="center")
        self.tree.column("status", width=70, anchor="center")

        tree_scroll = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)

        self.tree.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=(0, 12))
        tree_scroll.pack(side="right", fill="y", padx=(0, 12), pady=(0, 12))

        self._refresh_history()
        return frame

    def _refresh_history(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        mode_icon = {"工作中": "🔴", "短休息": "🟢", "长休息": "🔵"}
        for entry in self.history.get_all():
            icon = mode_icon.get(entry["mode"], "")
            self.tree.insert("", "end", values=(
                entry["time"],
                f"{icon} {entry['mode']}",
                f"{entry['duration']} 分钟",
                "完成" if entry["completed"] else "中断",
            ))

    def _clear_history(self):
        if messagebox.askyesno("确认", "确定要清空所有历史记录吗？"):
            self.history.clear()
            self._refresh_history()

    # ── Settings Tab ───────────────────────────────────

    def _build_settings_tab(self, parent):
        frame = tk.Frame(parent, bg=CLR.CARD)
        frame.pack(fill="both", expand=True, padx=1, pady=1)

        canvas = tk.Canvas(frame, bg=CLR.CARD, highlightthickness=0)
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        scroll_frame = tk.Frame(canvas, bg=CLR.CARD)

        scroll_frame.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        inner = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.bind("<Configure>",
            lambda e: canvas.itemconfig(inner, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=12)
        scrollbar.pack(side="right", fill="y", padx=(0, 12), pady=12)

        self._add_setting_slider(scroll_frame, "工作时长 (分钟)", "work_duration", 5, 60)
        self._add_setting_slider(scroll_frame, "短休息时长 (分钟)", "short_break", 1, 30)
        self._add_setting_slider(scroll_frame, "长休息时长 (分钟)", "long_break", 5, 45)
        self._add_setting_slider(scroll_frame, "长休息间隔 (轮)", "long_break_interval", 2, 8)

        ttk.Separator(scroll_frame, orient="horizontal").pack(fill="x", pady=12)

        self._add_toggle(scroll_frame, "auto_switch", "自动切换到下一阶段")

        canvas.bind("<Enter>",
            lambda e: canvas.bind_all("<MouseWheel>",
                lambda ev: canvas.yview_scroll(int(-1 * (ev.delta / 120)), "units")))
        canvas.bind("<Leave>",
            lambda e: canvas.unbind_all("<MouseWheel>"))

        return frame

    def _add_setting_slider(self, parent, label, key, min_val, max_val):
        row = tk.Frame(parent, bg=CLR.CARD)
        row.pack(fill="x", padx=12, pady=8)

        val = self.settings[key]
        var = tk.IntVar(value=val)
        var.trace("w", lambda *a, k=key, v=var: self._on_duration_change(k, v.get()))

        tk.Label(
            row, text=label, font=("Microsoft YaHei", 10),
            bg=CLR.CARD, fg=CLR.TEXT,
        ).pack(anchor="w")

        sr = tk.Frame(row, bg=CLR.CARD)
        sr.pack(fill="x", pady=(4, 0))

        ttk.Scale(
            sr, from_=min_val, to=max_val, variable=var, orient="horizontal",
        ).pack(side="left", fill="x", expand=True)

        val_label = tk.Label(
            sr, text=str(val), font=("Consolas", 12, "bold"),
            bg=CLR.CARD, fg=CLR.CYAN, width=4,
        )
        val_label.pack(side="left", padx=(12, 0))

        setattr(self, f"_scale_{key}", (var, val_label))

    def _add_toggle(self, parent, key, label):
        row = tk.Frame(parent, bg=CLR.CARD)
        row.pack(fill="x", padx=12, pady=5)

        tk.Label(
            row, text=label, font=("Microsoft YaHei", 10),
            bg=CLR.CARD, fg=CLR.TEXT,
        ).pack(side="left")

        var = tk.BooleanVar(value=self.settings[key])
        var.trace("w", lambda *a, k=key, v=var: self._on_toggle(k, v.get()))
        tk.Checkbutton(
            row, variable=var, bg=CLR.CARD, activebackground=CLR.CARD,
        ).pack(side="right")
        setattr(self, f"_toggle_{key}", var)

    def _on_duration_change(self, key, value):
        var, label = getattr(self, f"_scale_{key}")
        label.config(text=str(value))
        self.settings[key] = value
        if not self.running:
            self._reset_timer()

    def _on_toggle(self, key, value):
        self.settings[key] = value

    # ── Timer Logic ────────────────────────────────────

    def _start(self):
        if not self.running:
            self.running = True
            self.btn_start.config_state("disabled")
            self.btn_pause.config_state("normal")
            self._tick()

    def _pause(self):
        self.running = False
        if self._after_id:
            self.after_cancel(self._after_id)
            self._after_id = None
        self.btn_start.config_state("normal")
        self.btn_pause.config_state("disabled")

    def _reset(self):
        self.running = False
        if self._after_id:
            self.after_cancel(self._after_id)
            self._after_id = None
        self._reset_timer()
        self.btn_start.config_state("normal")
        self.btn_pause.config_state("disabled")

    def _reset_timer(self):
        durations = {
            Mode.WORK:        self.settings["work_duration"],
            Mode.SHORT_BREAK: self.settings["short_break"],
            Mode.LONG_BREAK:  self.settings["long_break"],
        }
        self.remaining = durations[self.mode] * 60
        self.total_seconds = self.remaining
        self._update_display()

    def _tick(self):
        if not self.running:
            return
        if self.remaining > 0:
            self.remaining -= 1
            self._update_display()
            self._after_id = self.after(1000, self._tick)
        else:
            self._on_timer_done()

    def _on_timer_done(self):
        self.running = False
        duration_min = self.total_seconds // 60

        self.history.add(self.mode.value, duration_min, completed=True)
        self._refresh_history()

        if self.mode == Mode.WORK:
            self.session_count += 1
            self._refresh_dots()
            if self.session_count >= self.settings["long_break_interval"]:
                self.mode = Mode.LONG_BREAK
                self.session_count = 0
                self._refresh_dots()
            else:
                self.mode = Mode.SHORT_BREAK
        else:
            self.mode = Mode.WORK

        msg = (f"开始 {self.mode.value} 吧！"
               if self.mode == Mode.WORK else
               f"时间到！进入 {self.mode.value} ~")

        self._reset_timer()
        self.btn_start.config_state("normal")
        self.btn_pause.config_state("disabled")
        self._update_display()

        self.lift()
        self._fly_airplane(msg)

        if self.settings["auto_switch"]:
            self.after(1200, self._start)

    def _update_display(self):
        mins, secs = divmod(self.remaining, 60)
        ratio = self.remaining / self.total_seconds if self.total_seconds > 0 else 0

        self._draw_ring(ratio)
        self.canvas.itemconfig(self._time_text, text=f"{mins:02d}:{secs:02d}")

        session_label = self.session_count + 1 if self.mode == Mode.WORK else self.session_count
        self.mode_label.config(text=f"{self.mode.value}  #{session_label}")

    # ── Canvas Ring ─────────────────────────────────────

    def _draw_ring(self, ratio):
        self.canvas.delete("all")
        cx, cy, r = 130, 130, 100
        width = 12

        self.canvas.create_arc(
            cx - r, cy - r, cx + r, cy + r,
            start=90, extent=-359.9,
            width=width, outline=CLR.RING_BG, style="arc",
        )

        color = {
            Mode.WORK:        CLR.RING_WORK,
            Mode.SHORT_BREAK: CLR.RING_SHORT,
            Mode.LONG_BREAK:  CLR.RING_LONG,
        }[self.mode]

        if ratio > 0:
            self.canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=90, extent=-(360 * ratio),
                width=width, outline=color, style="arc",
            )

        mins, secs = divmod(self.remaining, 60)
        self._time_text = self.canvas.create_text(
            cx, cy, text=f"{mins:02d}:{secs:02d}",
            font=("Consolas", 38, "bold"), fill=CLR.TEXT,
        )

    # ── Airplane Animation ──────────────────────────────

    def _fly_airplane(self, msg):
        """Animate a small airplane banner flying across the top of the screen."""
        fly = tk.Toplevel(self)
        fly.overrideredirect(True)
        fly.attributes("-topmost", True)
        fly.configure(bg=CLR.BG)

        # Banner card
        inner = tk.Frame(fly, bg=CLR.CARD, padx=18, pady=10)
        inner.pack()

        tk.Label(
            inner, text=f"✈️  {msg}",
            font=("Microsoft YaHei", 12, "bold"),
            bg=CLR.CARD, fg=CLR.CYAN_DARK,
        ).pack()

        fly.update_idletasks()
        fw = fly.winfo_width()
        fh = fly.winfo_height()

        screen_w = self.winfo_screenwidth()
        start_x = screen_w
        end_x = -fw
        fly_y = 100

        fly.geometry(f"+{start_x}+{fly_y}")
        fly.deiconify()

        steps = 80
        duration = 1800  # ms total
        interval = duration // steps
        dx = (end_x - start_x) / steps

        def _step(i=0):
            if i >= steps:
                fly.destroy()
                return
            x = int(start_x + dx * i)
            # slight vertical wave
            import math
            y = int(fly_y + 15 * math.sin(i * math.pi / 10))
            try:
                fly.geometry(f"+{x}+{y}")
            except tk.TclError:
                return
            fly.after(interval, lambda: _step(i + 1))

        _step()

    # ── Tk Styles for Buttons ──────────────────────────

    def _make_small_btn(self, parent, text, bg, command, height=34):
        return RoundedButton(
            parent, text=text, bg=bg, fg="white",
            font=("Microsoft YaHei", 9), command=command, height=height,
        )


# ── Entry Point ────────────────────────────────────────

if __name__ == "__main__":
    app = PomodoroApp()
    app.mainloop()
