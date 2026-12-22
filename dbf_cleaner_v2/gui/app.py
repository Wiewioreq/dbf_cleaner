import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime
import logging
import ttkbootstrap as tb

from core.processor import DBFProcessor
from core.models import AnalysisResult
from gui.themes import Theme


class GuiLoggerHandler(logging.Handler):
    def __init__(self, widget: tk.Text):
        super().__init__()
        self.widget = widget

    def emit(self, record):
        msg = self.format(record)
        self.widget.configure(state='normal')
        self.widget.insert('end', msg + '\n')
        self.widget.see('end')
        self.widget.configure(state='disabled')


class App(tb.Window):
    def __init__(self):
        super().__init__(themename="cyborg")
        self.title("DBF Record Cleaner")
        self.resizable(True, True)
        self.geometry("1000x720")
        self.theme = Theme()
        self.processor = DBFProcessor()

        self.file_var = tk.StringVar()
        today = datetime.today()
        self.day_var = tk.StringVar(value=str(today.day))
        self.month_var = tk.StringVar(value=str(today.month))
        self.year_var = tk.StringVar(value=str(today.year))

        self.analysis: AnalysisResult | None = None

        self._build_ui()
        self._log("Application started. Select a DBF file and enter a cutoff date.")
        self._log("TIP: Click 'Diagnose' first to inspect how the Dt column is stored.")

    def _build_ui(self):
        # File frame
        f_file = ttk.LabelFrame(self, text="DBF File")
        f_file.pack(fill="x", padx=10, pady=(10, 5))
        ttk.Entry(f_file, textvariable=self.file_var, width=72).pack(side="left", padx=(8, 6), pady=8)
        ttk.Button(f_file, text="Browse…", command=self._browse).pack(side="left", padx=(0, 8))

        # Date frame
        f_date = ttk.LabelFrame(self, text="Delete records older than:")
        f_date.pack(fill="x", padx=10, pady=5)

        ttk.Label(f_date, text="Day:").grid(row=0, column=0, sticky="e", padx=(8, 4), pady=8)
        ttk.Entry(f_date, textvariable=self.day_var, width=5, justify="center").grid(row=0, column=1)

        ttk.Label(f_date, text="Month:").grid(row=0, column=2, sticky="e", padx=(12, 4))
        ttk.Entry(f_date, textvariable=self.month_var, width=5, justify="center").grid(row=0, column=3)

        ttk.Label(f_date, text="Year:").grid(row=0, column=4, sticky="e", padx=(12, 4))
        ttk.Entry(f_date, textvariable=self.year_var, width=8, justify="center").grid(row=0, column=5, padx=(0, 8))

        # Buttons
        f_btn = ttk.Frame(self)
        f_btn.pack(fill="x", padx=10, pady=5)
        ttk.Button(f_btn, text="Preview", width=18, command=self._preview).pack(side="left", padx=(0, 6))
        ttk.Button(f_btn, text="Clean Old Records", width=22, command=self._clean).pack(side="left")
        ttk.Button(f_btn, text="Diagnose", width=12, command=self._diagnose).pack(side="right")

        # Status
        f_status = ttk.LabelFrame(self, text="Status")
        f_status.pack(fill="x", padx=10, pady=5)

        self.lbl_total = ttk.Label(f_status, text="Total records (incl. deleted): –")
        self.lbl_marked = ttk.Label(f_status, text="Currently marked for deletion: –")
        self.lbl_recall = ttk.Label(f_status, text="Will be recalled (newer): –")
        self.lbl_remove = ttk.Label(f_status, text="Will be packed/removed (older): –")
        self.lbl_remaining = ttk.Label(f_status, text="Records after cleanup: –")

        for i, w in enumerate([self.lbl_total, self.lbl_marked, self.lbl_recall, self.lbl_remove, self.lbl_remaining]):
            w.grid(row=i, column=0, sticky="w", padx=8, pady=2)

        # Progress
        f_prog = ttk.Frame(self)
        f_prog.pack(fill="x", padx=10, pady=(0, 5))
        ttk.Label(f_prog, text="Progress").pack(side="left", padx=8)
        self.pb = ttk.Progressbar(f_prog, length=360, mode="determinate")
        self.pb.pack(side="left", padx=8)

        # Log
        f_log = ttk.LabelFrame(self, text="Log")
        f_log.pack(fill="both", expand=True, padx=10, pady=(5, 10))
        self.txt = tk.Text(f_log, height=16, wrap="word", state="disabled")
        self.txt.pack(fill="both", expand=True, padx=8, pady=8)

        # Footer
        ttk.Label(self, text="Made by Pawel", foreground=self.theme.text_muted).pack(fill="x", padx=10, pady=(0, 8))

        # Attach logger to GUI
        handler = GuiLoggerHandler(self.txt)
        handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(message)s'))
        self.processor.logger.addHandler(handler)

    # -------------------- helpers --------------------
    def _log(self, msg: str):
        self.txt.configure(state="normal")
        self.txt.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
        self.txt.see("end")
        self.txt.configure(state="disabled")

    def _browse(self):
        path = filedialog.askopenfilename(
            title="Select DBF file",
            filetypes=[("DBF files", "*.dbf *.DBF"), ("All files", "*.*")]
        )
        if path:
            self.file_var.set(path)
            self._log(f"Selected file: {path}")

    def _get_cutoff(self):
        try:
            d = int(self.day_var.get())
            m = int(self.month_var.get())
            y = int(self.year_var.get())
            return datetime(y, m, d)
        except (ValueError, TypeError):
            messagebox.showerror("Error", "Please enter a valid date (day, month, year).")
            return None

    def _validate(self):
        path = self.file_var.get().strip()
        if not path:
            messagebox.showwarning("Warning", "Please select a DBF file first.")
            return None
        if not os.path.isfile(path):
            messagebox.showerror("Error", f"File does not exist:\n{path}")
            return None
        cutoff = self._get_cutoff()
        if cutoff is None:
            return None
        return path, cutoff

    def _set_progress(self, val: int):
        val = max(0, min(100, int(val)))
        self.pb['value'] = val
        self.update_idletasks()

    # -------------------- actions --------------------
    def _diagnose(self):
        path = self.file_var.get().strip()
        if not path or not os.path.isfile(path):
            messagebox.showwarning("Warning", "Please select a valid DBF file first.")
            return

        try:
            out = self.processor.diagnose(path)
        except Exception as e:
            messagebox.showerror("Error", f"Cannot open file:\n{e}")
            return

        self._log("=" * 60)
        self._log("DIAGNOSIS")
        self._log(f"File: {out['path']}")
        self._log(f"Total records: {out['total']}")
        self._log(f"Fields: {out['fields']}")

        for s in out["structure"]:
            self._log(f"  Structure: {s}")

        if out["dt_col"] is None:
            self._log("WARNING: No 'Dt'/'DT' column found!")
            if out["samples"]:
                self._log("Showing first record, all fields:")
                _, dump = out["samples"][0]
                for fn, val, typ in dump:
                    self._log(f"  {fn} = {val} (type: {typ})")
            self._log("=" * 60)
            return

        self._log(f"Dt column found: '{out['dt_col']}'")
        for item in out["samples"]:
            if isinstance(item, dict):
                if "error" in item:
                    self._log(f"  Rec[{item.get('index')}]: ERROR: {item['error']}")
                else:
                    suffix = " (last)" if item.get("last") else ""
                    self._log(
                        f"  Rec[{item['index']}]"
                        f"{suffix}: raw={item['raw']}  type={item['type']}  parsed={item['parsed']}  deleted={item['deleted']}"
                    )

        self._log(f"Parse results: {out['parse_ok']} OK, {out['parse_fail']} FAILED out of {out['total']}")
        self._log("=" * 60)

    def _preview(self):
        result = self._validate()
        if result is None:
            return
        path, cutoff = result

        self._log(f"Preview – cutoff date: {cutoff.strftime('%d/%m/%Y')}")

        try:
            self._set_progress(0)
            info = self.processor.analyze(path, cutoff, progress_cb=self._set_progress)
        except Exception as e:
            messagebox.showerror("Read Error", str(e))
            self._log(f"ERROR: {e}")
            return

        self.analysis = info
        remaining = len(info.to_recall) + info.not_marked
        marked_total = len(info.to_recall) + info.to_remove

        self.lbl_total.config(text=f"Total records (incl. deleted): {info.total}")
        self.lbl_marked.config(text=f"Currently marked for deletion: {marked_total}")
        self.lbl_recall.config(text=f"Will be recalled (newer/equal): {len(info.to_recall)}")
        self.lbl_remove.config(text=f"Will be packed/removed (older): {info.to_remove}")
        self.lbl_remaining.config(text=f"Records after cleanup: {remaining}")

        if info.parse_fail > 0:
            self._log(f"WARNING: {info.parse_fail} records could not be parsed from Dt column!")

        self._log(
            f"Preview complete: {info.total} total, "
            f"{marked_total} marked, "
            f"{len(info.to_recall)} to recall, "
            f"{info.to_remove} to remove, "
            f"{remaining} will remain."
        )
        self._set_progress(100)

    def _clean(self):
        result = self._validate()
        if result is None:
            return
        path, cutoff = result

        self._log(f"Cleaning – cutoff date: {cutoff.strftime('%d/%m/%Y')}")

        try:
            self._set_progress(0)
            info = self.processor.analyze(path, cutoff, progress_cb=self._set_progress)
        except Exception as e:
            messagebox.showerror("Read Error", str(e))
            self._log(f"ERROR: {e}")
            return

        self.analysis = info
        remaining = len(info.to_recall) + info.not_marked

        if info.to_remove == 0 and len(info.to_recall) == 0:
            messagebox.showinfo("Info", "Nothing to do – no records to recall or remove.")
            self._log("Nothing to do.")
            return

        confirm = messagebox.askyesno(
            "Confirm Cleanup",
            f"Cutoff date: {cutoff.strftime('%d/%m/%Y')}\n\n"
            f"• Recall (unmark) {len(info.to_recall)} records (newer/equal)\n"
            f"• Pack (permanently remove) {info.to_remove} records (older)\n\n"
            f"Records after cleanup: {remaining}\n\n"
            f"A backup will be saved as .bak\n\n"
            f"Proceed?",
        )
        if not confirm:
            self._log("Cleanup cancelled by user.")
            return

        try:
            out = self.processor.clean(info, progress_cb=self._set_progress)
            recalled_count = out["recalled_count"]
            removed_count = out["removed_count"]
            final_count = out["final_count"]
        except Exception as e:
            bak_path = path + ".bak"
            messagebox.showerror(
                "Write Error",
                f"Failed during cleanup:\n{e}\n\nOriginal file backed up at: {bak_path}",
            )
            self._log(f"WRITE ERROR: {e}")
            return

        self.lbl_total.config(text=f"Total records (incl. deleted): {final_count}")
        self.lbl_marked.config(text="Currently marked for deletion: 0")
        self.lbl_recall.config(text="Will be recalled (newer/equal): 0")
        self.lbl_remove.config(text="Will be packed/removed (older): 0")
        self.lbl_remaining.config(text=f"Records after cleanup: {final_count}")

        self._log(f"DONE! {final_count} records remain in file.")
        messagebox.showinfo(
            "Success",
            f"Recalled {recalled_count} newer records.\n"
            f"Permanently removed {removed_count} older records.\n"
            f"{final_count} records remain.\n\n"
            f"Backup: {path}.bak",
        )
        self._set_progress(100)


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()