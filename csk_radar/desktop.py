"""Standalone Tk desktop app. All hardware and file I/O runs off the UI thread."""
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .app import record
from .core import FS
from .stream import demo_frames, devices, open_radar
from .tools import prepare

INK, MUTED, GREEN, BG = "#122f37", "#506970", "#00776c", "#f1f6f5"
FONT = "Hiragino Sans" if sys.platform == "darwin" else "Yu Gothic UI"
STATES = {
    "collecting": "約10秒分のデータを収集中",
    "no target": "チップ面を胸に向けてください",
    "motion": "体動が大きい区間です",
    "weak motion": "動きが小さすぎます",
    "uncertain": "周期を確認中",
    "periodic": "周期的な動きを検出",
    "clipped": "信号が飽和しています",
}


class Desktop:
    def __init__(self, root):
        self.root = root
        root.title("BGT60 Breathing")
        root.geometry("780x590")
        root.minsize(700, 560)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.folder = Path.home() / "Documents" / "BGT60 Breathing"
        self.stop = threading.Event()
        self.running = self.closing = False
        self.messages = queue.SimpleQueue()
        self.wave = []
        self.last_output = None
        self.error = None
        self.rate = tk.StringVar(value="—")
        self.status = tk.StringVar(value="チップ面を胸から40〜70 cm離して固定してください")
        self.detail = tk.StringVar(value="開始すると呼吸に伴う動きを記録します")
        self.mode = tk.StringVar(value="待機中")
        self.location = tk.StringVar(value=str(self.folder))

        def row():
            frame = tk.Frame(root, bg=BG)
            frame.pack(fill="x", padx=26, pady=6)
            return frame

        def label(parent, text, size=12, color=INK, bold=False):
            kw = {"textvariable": text} if isinstance(text, tk.Variable) else {"text": text}
            return tk.Label(parent, bg=BG, fg=color, font=(FONT, size, "bold" if bold else "normal"), **kw)

        top = row()
        label(top, "BGT60 Breathing", 19, INK, True).pack(side="left", pady=6)
        label(top, self.mode, 12, GREEN, True).pack(side="right")
        controls = row()
        self.port = ttk.Combobox(controls, state="readonly", width=26)
        self.port.pack(side="left")
        self.refresh = ttk.Button(controls, text="再検索", width=7, command=self.scan)
        self.refresh.pack(side="left", padx=5)
        self.live = ttk.Button(controls, text="実測を開始", command=lambda: self.start(False))
        self.live.pack(side="right")
        self.demo = ttk.Button(controls, text="デモ", width=8, command=lambda: self.start(True))
        self.demo.pack(side="right", padx=5)
        self.finish = ttk.Button(controls, text="停止", width=7, command=self.stop.set, state="disabled")
        self.finish.pack(side="right")
        values = row()
        label(values, self.rate, 31, GREEN, True).pack(side="left")
        label(values, "回 / 分", 11, MUTED).pack(side="left", padx=6)
        label(values, self.status, 12).pack(side="right")
        self.canvas = tk.Canvas(root, bg="white", height=130, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=26, pady=5)
        self.canvas.bind("<Configure>", lambda _: self.plot())
        label(row(), self.detail, 11, MUTED).pack(side="left")
        output = row()
        self.choose = ttk.Button(output, text="保存先を変更", command=self.select)
        self.choose.pack(side="left")
        ttk.Button(output, text="フォルダを開く", command=self.open_folder).pack(side="right")
        label(output, self.location, 10, MUTED).pack(side="left", padx=8, fill="x", expand=True)
        label(row(), "研究用の変位推定です。デモは合成信号を使います。", 10, MUTED).pack(side="left", pady=3)
        self.scan()
        root.after(80, self.poll)

    def scan(self):
        try:
            names = [p.device for p in devices()]
        except Exception as exc:
            self.status.set(str(exc)[:45])
            names = []
        self.port["values"] = names
        self.port.set(names[0] if len(names) == 1 else "ポートを選択" if names else "KitProg3 未接続")
        self.live.configure(state="normal" if names else "disabled")

    def select(self):
        path = filedialog.askdirectory()
        if path:
            self.folder = Path(path)
            self.location.set(path)
            self.last_output = None

    def open_folder(self):
        try:
            target = self.last_output if self.last_output and self.last_output.is_dir() else self.folder
            target.mkdir(parents=True, exist_ok=True)
            if sys.platform == "win32":
                os.startfile(target)
            else:
                subprocess.Popen(["/usr/bin/open", str(target)])
        except OSError as exc:
            messagebox.showerror("保存先を開けません", str(exc))

    def plot(self):
        c = self.canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 150 or h < 80:
            return
        c.create_text(18, 20, anchor="w", text="胸の変位  /  mm", fill=INK, font=(FONT, 12, "bold"))
        c.create_text(w-18, 20, anchor="e", text="直近 30 秒", fill=MUTED, font=(FONT, 11))
        mid, scale = (h+12)/2, (h-88)/2
        limit = max([1.0, *(abs(v) for v in self.wave)]) * 1.05
        for i in (-1, 0, 1):
            y = mid - i*scale
            c.create_text(44, y, anchor="e", text=f"{limit*i:.1f}", fill=MUTED)
            c.create_line(54, y, w-24, y, fill="#d9e5e3")
        for i in (0, 10, 20, 30):
            x = w-24-i/30*(w-78)
            c.create_text(x, h-17, text=f"{-i} s", fill=MUTED)
        if len(self.wave) > 1:
            points = [(w-24-(len(self.wave)-1-i)*(w-78)/(30*FS), mid-v*scale/limit)
                      for i, v in enumerate(self.wave)]
            c.create_line(*points, fill=GREEN, width=2, joinstyle="round")

    def start(self, demo, smoke=False):
        if self.running:
            return
        port = self.port.get()
        if not demo:
            if self.port.current() < 0:
                messagebox.showinfo("基板の選択", "対象の KitProg3 ポートを選択してください。")
                return
            if not messagebox.askokcancel("BGT60TR13C の確認",
                    f"{port} の基板をリセットし、RAM で取得を開始します。\n"
                    "BGT60TR13C Wing と確認済みの起動ファームが必要です。\n"
                    "初回は Infineon の公式ツールと設定をダウンロードします。"):
                return
        self.stop.clear()
        self.running = True
        self.error = None
        self.mode.set("デモ  /  合成信号" if demo else "実測  /  BGT60TR13C")
        self.status.set("準備中" if demo else "実機用ツールを準備中")
        self.detail.set("保存先を準備しています")
        self.rate.set("—")
        self.wave = []
        self.plot()
        for ctl in (self.port, self.refresh, self.live, self.demo, self.choose):
            ctl.configure(state="disabled")
        self.finish.configure(state="normal")
        prefix = "demo" if demo else "live"
        folder = self.folder / (prefix + "_" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        self.last_output = folder

        def update(elapsed, state, result, count, lost, bad):
            y = result.get("wave", [])[-int(FS*30):]
            self.messages.put(("data", (elapsed, state, result.get("br_bpm"), list(y),
                                        result.get("br_range_m"), count, lost, bad)))

        def worker():
            try:
                folder.parent.mkdir(parents=True, exist_ok=True)
                tools = None if demo else prepare()
                if self.stop.is_set():
                    self.messages.put(("done", (0, 0, 0)))
                    return
                source = (nullcontext(demo_frames(realtime=not smoke)) if demo
                          else open_radar(port, load=True, tools=tools))
                with source as stream:
                    stats = record(stream, folder, demo=demo, seconds=30 if smoke else 0,
                                   plot=False, update=update, stop=self.stop)
                self.messages.put(("done", stats))
            except Exception as exc:
                self.messages.put(("error", str(exc)))

        threading.Thread(target=worker, name="Recorder").start()

    def close(self):
        if self.running:
            self.closing = True
            self.stop.set()
            self.status.set("停止中")
        else:
            self.root.destroy()

    def poll(self):
        while not self.messages.empty():
            kind, value = self.messages.get()
            if kind == "data":
                t, state, bpm, self.wave, distance, n, lost, bad = value
                self.status.set(STATES[state])
                self.rate.set(f"{bpm:.1f}" if state == "periodic" and bpm else "—")
                pos = f"  ·  {distance:.2f} m" if distance else ""
                self.detail.set(f"{int(t)//60:02d}:{int(t)%60:02d}{pos}  ·  {n} フレーム  ·  欠落 {lost}  ·  CRC エラー {bad}")
                self.plot()
                continue
            self.running = False
            self.finish.configure(state="disabled")
            for ctl in (self.refresh, self.demo, self.choose):
                ctl.configure(state="normal")
            self.port.configure(state="readonly")
            self.scan()
            if kind == "done":
                self.status.set("保存しました" if value[0] else "停止しました")
                self.detail.set(f"{value[0]} フレーム  ·  欠落 {value[1]}  ·  CRC エラー {value[2]}")
            else:
                self.error = value
                self.status.set("計測を中断しました")
                self.detail.set("接続と保存先を確認してください")
                if not self.closing and "--smoke" not in sys.argv:
                    messagebox.showerror("計測エラー", value[-900:])
            if self.closing:
                self.root.destroy()
                return
        self.root.after(80, self.poll)


def main():
    root = tk.Tk()
    app = Desktop(root)
    if "--smoke" in sys.argv:
        root.withdraw()
        with tempfile.TemporaryDirectory() as directory:
            app.folder = Path(directory)
            app.start(True, smoke=True)
            def finish():
                if app.running:
                    root.after(100, finish)
                else:
                    root.quit()
            root.after(100, finish)
            root.after(30000, root.quit)
            root.mainloop()
            if app.running or app.error or not app.wave or app.rate.get() != "15.0":
                raise RuntimeError(app.error or "Demo did not complete")
            assert (app.last_output / "frames.bin").stat().st_size == 375 * 782
            assert json.loads((app.last_output / "meta.json").read_text())["source"] == "demo"
            root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()
