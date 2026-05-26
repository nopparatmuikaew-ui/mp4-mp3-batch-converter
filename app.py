import ctypes
import queue
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import customtkinter as ctk
from PIL import Image
from tkinter import filedialog, messagebox, ttk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:
    DND_FILES = None
    TkinterDnD = None


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

QUALITY_PRESETS = {
    "Standard (128 kbps)": "128k",
    "High (192 kbps)": "192k",
    "Best (320 kbps)": "320k",
}


class MP4ToMP3App(ctk.CTk if TkinterDnD is None else TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self._set_windows_app_id()
        self.title("MP4 -> MP3 Batch Converter")
        self.geometry("1260x840")
        self.minsize(1180, 780)

        self.file_items = []
        self.output_dir = Path.cwd()
        self.job_queue = queue.Queue()
        self.is_converting = False
        self.total_jobs = 0
        self.completed_jobs = 0

        self._set_app_icon()
        self._build_ui()
        self.after(120, self._poll_queue)

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=3)
        self.grid_rowconfigure(5, weight=1)

        header = ctk.CTkFrame(self, corner_radius=14)
        header.grid(row=0, column=0, padx=16, pady=(16, 10), sticky="ew")
        header.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(header, text="MP4 -> MP3 Batch Converter", font=ctk.CTkFont(size=36, weight="bold")).grid(
            row=0, column=0, padx=16, pady=16, sticky="w"
        )
        ctk.CTkLabel(
            header, text="Modern Dark UI | 3 Quality Presets | Batch Convert", text_color="#A7B0C0"
        ).grid(row=0, column=1, padx=16, pady=16, sticky="e")

        controls = ctk.CTkFrame(self, corner_radius=14)
        controls.grid(row=1, column=0, padx=16, pady=8, sticky="ew")
        for i in range(9):
            controls.grid_columnconfigure(i, weight=1)

        self.btn_import = ctk.CTkButton(controls, text="Import MP4", command=self.import_files, height=34)
        self.btn_import.grid(row=0, column=0, padx=6, pady=10, sticky="ew")

        self.quality_menu = ctk.CTkOptionMenu(controls, values=list(QUALITY_PRESETS.keys()), height=34)
        self.quality_menu.set("High (192 kbps)")
        self.quality_menu.grid(row=0, column=1, padx=6, pady=10, sticky="ew")

        self.btn_output = ctk.CTkButton(controls, text="Export Folder", command=self.select_output_dir, height=34)
        self.btn_output.grid(row=0, column=2, padx=6, pady=10, sticky="ew")

        self.btn_convert = ctk.CTkButton(controls, text="Convert", command=self.start_convert, height=34)
        self.btn_convert.grid(row=0, column=3, padx=6, pady=10, sticky="ew")

        self.btn_test = ctk.CTkButton(controls, text="Test ffmpeg", command=self.test_ffmpeg, height=34)
        self.btn_test.grid(row=0, column=4, padx=6, pady=10, sticky="ew")

        self.worker_menu = ctk.CTkOptionMenu(
            controls, values=["Workers: 1", "Workers: 2", "Workers: 3", "Workers: 4"], height=34
        )
        self.worker_menu.set("Workers: 2")
        self.worker_menu.grid(row=0, column=5, padx=6, pady=10, sticky="ew")

        self.btn_remove = ctk.CTkButton(controls, text="Remove Selected", command=self.remove_checked_files, height=34)
        self.btn_remove.grid(row=0, column=6, padx=6, pady=10, sticky="ew")

        self.btn_check_all = ctk.CTkButton(controls, text="Check All", command=self.check_all_files, height=34)
        self.btn_check_all.grid(row=0, column=7, padx=6, pady=10, sticky="ew")

        self.btn_uncheck_all = ctk.CTkButton(controls, text="Uncheck All", command=self.uncheck_all_files, height=34)
        self.btn_uncheck_all.grid(row=0, column=8, padx=6, pady=10, sticky="ew")

        self.drop_hint = ctk.CTkLabel(
            controls, text="Drag & drop unavailable (install tkinterdnd2). Use Import button.", text_color="#A7B0C0", anchor="w"
        )
        self.drop_hint.grid(row=1, column=0, columnspan=9, padx=10, pady=(0, 10), sticky="ew")

        queue_frame = ctk.CTkFrame(self, corner_radius=14)
        queue_frame.grid(row=2, column=0, padx=16, pady=8, sticky="nsew")
        queue_frame.grid_columnconfigure(0, weight=1)
        queue_frame.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(queue_frame, text="Batch Queue (Large Table View)", font=ctk.CTkFont(size=18, weight="bold")).grid(
            row=0, column=0, padx=16, pady=(12, 8), sticky="w"
        )

        table_wrap = ctk.CTkFrame(queue_frame, corner_radius=10)
        table_wrap.grid(row=1, column=0, padx=12, pady=(0, 6), sticky="nsew")
        table_wrap.grid_columnconfigure(0, weight=1)
        table_wrap.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(table_wrap, columns=("sel", "source", "size", "export", "status"), show="headings", height=20)
        self.tree.heading("sel", text="Sel")
        self.tree.heading("source", text="Source File")
        self.tree.heading("size", text="File Size")
        self.tree.heading("export", text="Export Name")
        self.tree.heading("status", text="Status")
        self.tree.column("sel", width=55, anchor="center", stretch=False)
        self.tree.column("source", width=540, anchor="w")
        self.tree.column("size", width=120, anchor="e", stretch=False)
        self.tree.column("export", width=360, anchor="w")
        self.tree.column("status", width=120, anchor="center", stretch=False)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        tree_scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        tree_scroll.grid(row=0, column=1, sticky="ns")

        edit_row = ctk.CTkFrame(queue_frame, corner_radius=10)
        edit_row.grid(row=2, column=0, padx=12, pady=(0, 10), sticky="ew")
        edit_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(edit_row, text="Selected Export Name").grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.selected_export_entry = ctk.CTkEntry(edit_row, placeholder_text="Edit export name for selected row")
        self.selected_export_entry.grid(row=0, column=1, padx=10, pady=10, sticky="ew")
        self.btn_apply_export = ctk.CTkButton(edit_row, text="Apply", width=100, command=self.apply_selected_export_name)
        self.btn_apply_export.grid(row=0, column=2, padx=8, pady=10)
        self.btn_remove_row = ctk.CTkButton(
            edit_row, text="Remove", width=100, fg_color="#B33A3A", hover_color="#9B2F2F", command=self.remove_current_row
        )
        self.btn_remove_row.grid(row=0, column=3, padx=(0, 10), pady=10)

        self.status_var = ctk.StringVar(value=f"Export Folder: {self.output_dir}")
        ctk.CTkLabel(self, textvariable=self.status_var, text_color="#A7B0C0", anchor="w").grid(
            row=3, column=0, padx=20, pady=(2, 6), sticky="ew"
        )

        self.progress = ctk.CTkProgressBar(self, corner_radius=8, height=12)
        self.progress.configure(mode="determinate")
        self.progress.set(0)
        self.progress.grid(row=4, column=0, padx=16, pady=(0, 10), sticky="ew")

        log_frame = ctk.CTkFrame(self, corner_radius=14)
        log_frame.grid(row=5, column=0, padx=16, pady=(0, 16), sticky="nsew")
        log_frame.grid_columnconfigure(0, weight=1)
        log_frame.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(log_frame, text="Conversion Log", font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, padx=12, pady=(10, 4), sticky="w"
        )
        ctk.CTkButton(log_frame, text="Clear Log", width=100, command=self.clear_log).grid(
            row=0, column=0, padx=12, pady=(10, 4), sticky="e"
        )
        self.log_text = ctk.CTkTextbox(log_frame, height=120, corner_radius=10)
        self.log_text.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self.log_text.configure(state="disabled")

        self._setup_dnd()

    def _setup_dnd(self):
        if TkinterDnD is None or DND_FILES is None:
            return
        self.drop_hint.configure(text="Drag & drop .mp4 files anywhere in this window")
        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._on_drop_files)

    def import_files(self):
        paths = filedialog.askopenfilenames(title="Select MP4 files", filetypes=[("MP4 files", "*.mp4"), ("All files", "*.*")])
        if paths:
            self._add_files(paths)

    def _on_drop_files(self, event):
        if event.data:
            self._add_files(self.tk.splitlist(event.data))

    def _add_files(self, paths):
        added = 0
        for p in paths:
            path = Path(str(p).strip().strip('"'))
            if path.suffix.lower() != ".mp4":
                continue
            if any(it["source"] == path for it in self.file_items):
                continue
            self.file_items.append({"source": path, "export": path.stem, "selected": False, "status": "Queued"})
            added += 1
        self._render_table()
        self.status_var.set(f"Loaded {len(self.file_items)} file(s)")
        if added:
            self._append_log(f"[INFO] Added {added} file(s) to queue")

    def _render_table(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for i, item in enumerate(self.file_items, start=1):
            self.tree.insert(
                "",
                "end",
                iid=str(i - 1),
                values=("☑" if item["selected"] else "☐", f"{i}. {item['source'].name}", self._human_size(item["source"]), item["export"], item["status"]),
            )

    def _on_tree_click(self, event):
        if self.tree.identify("region", event.x, event.y) != "cell":
            return
        col = self.tree.identify_column(event.x)
        row = self.tree.identify_row(event.y)
        if not row:
            return
        idx = int(row)
        if col == "#1":
            self.file_items[idx]["selected"] = not self.file_items[idx]["selected"]
            self._render_table()

    def _on_tree_select(self, _event):
        selected = self.tree.selection()
        if not selected:
            return
        idx = int(selected[0])
        self.selected_export_entry.delete(0, "end")
        self.selected_export_entry.insert(0, self.file_items[idx]["export"])

    def apply_selected_export_name(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("No selection", "Select a row in Batch Queue first.")
            return
        idx = int(selected[0])
        value = self._safe_filename(self.selected_export_entry.get().strip()) or self.file_items[idx]["source"].stem
        self.file_items[idx]["export"] = value
        self._render_table()

    def remove_current_row(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("No selection", "Select a row in Batch Queue first.")
            return
        idx = int(selected[0])
        name = self.file_items[idx]["source"].name
        del self.file_items[idx]
        self._render_table()
        self.status_var.set(f"Loaded {len(self.file_items)} file(s)")
        self._append_log(f"[INFO] Removed row: {name}")

    def remove_checked_files(self):
        before = len(self.file_items)
        self.file_items = [it for it in self.file_items if not it["selected"]]
        removed = before - len(self.file_items)
        self._render_table()
        self.status_var.set(f"Loaded {len(self.file_items)} file(s)")
        self._append_log(f"[INFO] Removed {removed} file(s) from queue" if removed else "[INFO] No checked file to remove")

    def check_all_files(self):
        for item in self.file_items:
            item["selected"] = True
        self._render_table()

    def uncheck_all_files(self):
        for item in self.file_items:
            item["selected"] = False
        self._render_table()

    def select_output_dir(self):
        folder = filedialog.askdirectory(title="Select output folder")
        if folder:
            self.output_dir = Path(folder)
            self.status_var.set(f"Export Folder: {self.output_dir}")

    def _find_ffmpeg(self):
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            return ffmpeg
        for p in [Path("C:/ffmpeg/bin/ffmpeg.exe"), Path(__file__).parent / "ffmpeg" / "bin" / "ffmpeg.exe"]:
            if p.exists():
                return str(p)
        return None

    def test_ffmpeg(self):
        ffmpeg_path = self._find_ffmpeg()
        if not ffmpeg_path:
            messagebox.showerror("ffmpeg not found", "Cannot find ffmpeg in PATH.")
            return
        proc = subprocess.run([ffmpeg_path, "-version"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        line = proc.stdout.splitlines()[0] if proc.returncode == 0 and proc.stdout else "ffmpeg detected"
        self._append_log(f"[OK] {line}" if proc.returncode == 0 else "[FAIL] ffmpeg test failed")
        if proc.returncode == 0:
            messagebox.showinfo("ffmpeg found", line)
        else:
            messagebox.showerror("ffmpeg error", "ffmpeg exists but cannot execute")

    def start_convert(self):
        if self.is_converting:
            return
        if not self.file_items:
            messagebox.showwarning("No files", "Please import at least one MP4 file.")
            return
        ffmpeg_path = self._find_ffmpeg()
        if not ffmpeg_path:
            messagebox.showerror("ffmpeg not found", "Cannot find ffmpeg in PATH.")
            return

        jobs = []
        used_names = set()
        for item in self.file_items:
            src = item["source"]
            name = self._safe_filename(item["export"].strip()) or src.stem
            unique = self._make_unique_name(name, used_names)
            used_names.add(unique.lower())
            jobs.append((src, self.output_dir / f"{unique}.mp3"))
            item["status"] = "Queued"
        self._render_table()

        self.is_converting = True
        self.total_jobs = len(jobs)
        self.completed_jobs = 0
        self.progress.set(0)
        self.progress.configure(mode="indeterminate")
        self.progress.start()
        self._set_controls_state("disabled")
        self.status_var.set(f"Converting... 0/{self.total_jobs}")
        self._append_log(f"[START] Batch started | files={self.total_jobs} | quality={self.quality_menu.get()} | {self.worker_menu.get()}")

        bitrate = QUALITY_PRESETS[self.quality_menu.get()]
        workers = int(self.worker_menu.get().split(":")[1].strip())
        threading.Thread(target=self._convert_worker, args=(ffmpeg_path, bitrate, jobs, workers), daemon=True).start()

    def _convert_one(self, ffmpeg_path, bitrate, source, target):
        self.job_queue.put({"type": "running", "source": source})
        cmd = [ffmpeg_path, "-y", "-i", str(source), "-vn", "-acodec", "libmp3lame", "-b:a", bitrate, str(target)]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
        return {"type": "result", "source": source, "target": target, "ok": proc.returncode == 0, "stderr": proc.stderr[-3000:]}

    def _convert_worker(self, ffmpeg_path, bitrate, jobs, workers):
        with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
            futures = [ex.submit(self._convert_one, ffmpeg_path, bitrate, s, t) for s, t in jobs]
            for fut in as_completed(futures):
                try:
                    self.job_queue.put(fut.result())
                except Exception as ex_err:
                    self.job_queue.put({"type": "result", "source": Path("unknown"), "target": Path("unknown.mp3"), "ok": False, "stderr": str(ex_err)})
        self.job_queue.put({"done": True})

    def _poll_queue(self):
        try:
            while True:
                msg = self.job_queue.get_nowait()
                if msg.get("done"):
                    self.is_converting = False
                    self.progress.stop()
                    self.progress.configure(mode="determinate")
                    self.progress.set(1 if self.total_jobs else 0)
                    self._set_controls_state("normal")
                    self.status_var.set(f"Done: {self.completed_jobs}/{self.total_jobs} converted")
                    self._append_log(f"[DONE] Converted {self.completed_jobs}/{self.total_jobs} file(s)")
                    break
                if msg.get("type") == "running":
                    self._set_item_status(msg["source"], "Running")
                    self.status_var.set(f"Processing: {msg['source'].name} | done {self.completed_jobs}/{self.total_jobs}")
                    self._append_log(f"[RUN] {msg['source'].name}")
                    continue

                self.completed_jobs += 1
                if self.progress.cget("mode") != "determinate":
                    self.progress.stop()
                    self.progress.configure(mode="determinate")
                self.progress.set(self.completed_jobs / max(1, self.total_jobs))
                if msg["ok"]:
                    self._set_item_status(msg["source"], "Done")
                    self._append_log(f"[OK] {msg['source'].name} -> {msg['target'].name}")
                else:
                    self._set_item_status(msg["source"], "Failed")
                    self._append_log(f"[FAIL] {msg['source'].name}")
                    if msg["stderr"]:
                        self._append_log(msg["stderr"])
        except queue.Empty:
            pass
        self.after(120, self._poll_queue)

    def _set_item_status(self, source, status):
        for item in self.file_items:
            if item["source"] == source:
                item["status"] = status
                break
        self._render_table()

    def _set_controls_state(self, state):
        self.btn_import.configure(state=state)
        self.btn_output.configure(state=state)
        self.btn_convert.configure(state=state)
        self.btn_test.configure(state=state)
        self.btn_remove.configure(state=state)
        self.btn_check_all.configure(state=state)
        self.btn_uncheck_all.configure(state=state)
        self.btn_apply_export.configure(state=state)
        self.btn_remove_row.configure(state=state)
        self.quality_menu.configure(state=state)
        self.worker_menu.configure(state=state)
        self.selected_export_entry.configure(state=state)

    def clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _append_log(self, text):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    @staticmethod
    def _safe_filename(name):
        invalid = '<>:"/\\|?*'
        return "".join("_" if c in invalid else c for c in name).strip().strip(".")

    @staticmethod
    def _human_size(path: Path):
        try:
            size = path.stat().st_size
        except Exception:
            return "-"
        units = ["B", "KB", "MB", "GB", "TB"]
        idx = 0
        val = float(size)
        while val >= 1024 and idx < len(units) - 1:
            val /= 1024
            idx += 1
        return f"{int(val)} {units[idx]}" if idx == 0 else f"{val:.1f} {units[idx]}"

    def _make_unique_name(self, base_name, used_names):
        candidate = base_name
        index = 1
        while candidate.lower() in used_names or (self.output_dir / f"{candidate}.mp3").exists():
            candidate = f"{base_name}_{index}"
            index += 1
        return candidate

    def _set_app_icon(self):
        assets_dir = Path(__file__).parent / "assets"
        png_path = assets_dir / "app_icon.png"
        ico_path = assets_dir / "app_icon.ico"
        if not png_path.exists() and not ico_path.exists():
            return
        if not ico_path.exists() and png_path.exists():
            try:
                with Image.open(png_path) as img:
                    img.save(ico_path, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
            except Exception:
                pass
        try:
            if ico_path.exists():
                self.iconbitmap(default=str(ico_path))
            if png_path.exists():
                icon = ctk.CTkImage(light_image=Image.open(png_path), dark_image=Image.open(png_path), size=(64, 64))
                self.iconphoto(True, icon._light_image)
                self._icon_ref = icon
        except Exception:
            pass

    @staticmethod
    def _set_windows_app_id():
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("nopparatm.mp4mp3.converter")
        except Exception:
            pass


if __name__ == "__main__":
    MP4ToMP3App().mainloop()
