"""Tkinter GUI for Cloudflare IP Optimizer. Calls core/ modules only."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json, os, threading, queue
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent))

from core.cfscanner import parse_cf_httping_stdout
from core.filter import enrich_region, save_results, translate_to_iata
from core.v2rayn import (
    backup_db, find_target_profiles,
    get_profile_speed,
    restore_backup, get_all_profiles,
    get_or_create_subscription,
    clone_profiles_from_template, list_backups,
)

SCRIPT_DIR = Path(__file__).parent
CFG_FILE = str(SCRIPT_DIR / "config.json")
NL = chr(10)


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Cloudflare IP Optimizer")
        self.root.geometry("760x620")
        self.root.minsize(640, 520)
        self.config = self._load_config()
        self.msg_queue: queue.Queue[str] = queue.Queue()
        self._profile_index_id: str | None = None
        self.filtered_records = None
        self._build_ui()
        self._poll_msg_queue()
        if not self.config.get("cf_exe") or not self.config.get("v2ray_db"):
            self.root.after(200, self._first_run_prompt)

    def _load_config(self) -> dict:
        if os.path.isfile(CFG_FILE):
            with open(CFG_FILE, encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _save_config(self):
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)

    def _first_run_prompt(self):
        messagebox.showinfo("\u9996\u6b21\u8fd0\u884c", "\u8bf7\u9009\u62e9 cfst.exe \u548c guiNDB.db")
        cf = filedialog.askopenfilename(title="\u9009\u62e9 cfst.exe", filetypes=[("exe", "*.exe")])
        if cf:
            self.cf_path.set(cf)
            self.config["cf_exe"] = cf
        db = filedialog.askopenfilename(title="\u9009\u62e9 guiNDB.db", filetypes=[("db", "*.db")])
        if db:
            self.db_path.set(db)
            self.config["v2ray_db"] = db
            self._save_config()

    def _build_ui(self):
        pf = ttk.LabelFrame(self.root, text="\u8def\u5f84\u914d\u7f6e", padding=8)
        pf.pack(fill="x", padx=8, pady=(8, 0))
        self.cf_path = tk.StringVar(value=self.config.get("cf_exe", ""))
        self.db_path = tk.StringVar(value=self.config.get("v2ray_db", ""))
        self.kw_var = tk.StringVar(value="edgetunnel")
        self.region_var = tk.StringVar(value="HK,SG,JP,TW,KR,US,CA,GB,DE,FR,NL,IT,ES,PT,AU,IN,BR,AE,TR")
        ttk.Label(pf, text="cfst.exe:").grid(row=0, column=0, sticky="w")
        ttk.Entry(pf, textvariable=self.cf_path, width=50).grid(row=0, column=1, padx=4)
        ttk.Button(pf, text="\u6d4f\u89c8", command=lambda: self._browse("cf_exe", self.cf_path, [("exe", "*.exe")])).grid(row=0, column=2)
        ttk.Label(pf, text="guiNDB.db:").grid(row=1, column=0, sticky="w", pady=(4, 0))
        ttk.Entry(pf, textvariable=self.db_path, width=50).grid(row=1, column=1, padx=4, pady=(4, 0))
        ttk.Button(pf, text="\u6d4f\u89c8", command=lambda: self._browse("v2ray_db", self.db_path, [("db", "*.db")])).grid(row=1, column=2, pady=(4, 0))
        ttk.Label(pf, text="\u5173\u952e\u5b57").grid(row=2, column=0, sticky="w", pady=(4, 0))
        ttk.Entry(pf, textvariable=self.kw_var, width=30).grid(row=2, column=1, sticky="w", padx=4, pady=(4, 0))
        ttk.Label(pf, text="\u5730\u533a\u7801").grid(row=3, column=0, sticky="w", pady=(4, 0))
        ttk.Entry(pf, textvariable=self.region_var, width=50).grid(row=3, column=1, sticky="w", padx=4, pady=(4, 0))
        bf = ttk.Frame(self.root, padding=6)
        bf.pack(fill="x", padx=8)
        self.btn_run = ttk.Button(bf, text="\u5f00\u59cb\u6d4b\u901f/\u4f18\u9009", command=self._on_run, width=30)
        self.btn_run.pack(pady=4)
        rf = ttk.LabelFrame(self.root, text="\u7b5b\u9009\u7ed3\u679c (Top 5)", padding=6)
        rf.pack(fill="both", expand=True, padx=8)
        cols = ("#", "IP", "\u5730\u533a", "\u5ef6\u8fdf(ms)", "\u901f\u5ea6(MB/s)")
        self.tree = ttk.Treeview(rf, columns=cols, show="headings", height=5)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=80, anchor="center")
        self.tree.column("#", width=30)
        self.tree.column("IP", width=160)
        self.tree.pack(fill="both", expand=True)
        af = ttk.Frame(self.root, padding=6)
        af.pack(fill="x", padx=8)
        ttk.Button(af, text="\u5bfc\u5165 V2RayN", command=self._on_import).pack(side="left", padx=4)
        ttk.Button(af, text="\u56de\u6eda\u5907\u4efd", command=self._on_restore).pack(side="left", padx=4)
        ttk.Button(af, text="\u67e5\u770b\u5f85\u5220\u9664\u5217\u8868", command=self._on_pending).pack(side="left", padx=4)
        lf = ttk.LabelFrame(self.root, text="\u72b6\u6001\u65e5\u5fd7", padding=4)
        lf.pack(fill="x", padx=8, pady=(0, 8))
        self.log_text = tk.Text(lf, height=6, state="disabled", wrap="word")
        self.log_text.pack(fill="x")

    # --- run / worker ---
    def _on_run(self):
        cf = self.config.get("cf_exe", "")
        db = self.config.get("v2ray_db", "")
        if not os.path.isfile(cf):
            messagebox.showerror("\u9519\u8bef", "cfst.exe \u8def\u5f84\u65e0\u6548"); return
        if not os.path.isfile(db):
            messagebox.showerror("\u9519\u8bef", "guiNDB.db \u8def\u5f84\u65e0\u6548"); return
        self._log("\u6b63\u5728\u6d4b\u901f\uff08\u7ea62-10\u5206\u949f\uff09..")
        self._run_with_thread()

    def _run_with_thread(self):
        self.btn_run.configure(state="disabled", text="\u8fd0\u884c\u4e2d..")
        self.filtered_records = None
        for item in self.tree.get_children():
            self.tree.delete(item)
        t = threading.Thread(target=self._run_worker, daemon=True)
        t.start()

    def _run_worker(self):
        import subprocess as sp
        import heapq
        try:
            exe = os.path.normpath(self.config["cf_exe"])
            cf_dir = os.path.dirname(exe)
            # Double-check exe still exists (may have moved since _on_run check)
            if not os.path.isfile(exe):
                self._log(f"[错误] cfst.exe 不存在: {exe}")
                return
            cmd = [exe, "-n", "800", "-httping"]
            iata_codes = translate_to_iata(self._parse_regions())
            if iata_codes:
                colo_str = ",".join(iata_codes)
                cmd.extend(["-cfcolo", colo_str])
            # Log full command for debugging
            self._log(f"执行: {exe}")
            self._log(f"参数: -n 800 -httping" +
                      (f" -cfcolo {','.join(iata_codes)}" if iata_codes else ""))
            self._log(f"工作目录: {cf_dir}")
            try:
                proc = sp.run(cmd, timeout=600, cwd=cf_dir,
                               capture_output=True, text=True,
                               encoding="utf-8", errors="replace",
                               stdin=sp.DEVNULL,
                               creationflags=sp.CREATE_NO_WINDOW)
            except FileNotFoundError:
                self._log(f"[错误] 找不到 cfst.exe，请检查路径: {exe}")
                return
            except PermissionError:
                self._log(f"[错误] 没有权限执行 cfst.exe: {exe}")
                return
            except sp.TimeoutExpired:
                self._log("[错误] cfst.exe 执行超时（超过10分钟）")
                return
            self._log(f"cfst.exe 退出，返回码 {proc.returncode}")
            # Show stderr if present (may contain warnings or errors)
            if proc.stderr and proc.stderr.strip():
                self._log(f"[stderr] {proc.stderr.strip()[:500]}")
            if not proc.stdout.strip():
                self._log("[错误] 未获取到输出")
                if proc.returncode != 0:
                    self._log(f"[提示] 返回码非零 ({proc.returncode})，cfst.exe 可能不支持 -httping 参数或参数有误")
                return
            records = parse_cf_httping_stdout(proc.stdout)
            records = enrich_region(records)
            self._log(f"获取到 {len(records)} 条结果")
            if not records:
                self._log("结果为空")
                return
            top = heapq.nsmallest(10, records, key=lambda r: r.latency_ms)
            save_results(top, str(SCRIPT_DIR / "filtered_result.json"))
            self._log(f"筛选完成，Top {len(top)} IP")
            self.filtered_records = top
            self.root.after(0, self._populate_table, top)
        except Exception as e:
            self._log(f"[错误] {type(e).__name__}: {e}")
        finally:
            self.root.after(0, lambda: self.btn_run.configure(
                state="normal", text="\u5f00\u59cb\u6d4b\u901f/\u4f18\u9009"))

    def _populate_table(self, records):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for i, r in enumerate(records, 1):
            self.tree.insert("", "end", values=(
                i, r.ip, r.region_country,
                f"{r.latency_ms:.0f}", f"{r.download_speed_mbps:.1f}",
            ))

    def _on_import(self):
        if not self.filtered_records:
            messagebox.showinfo("\u63d0\u793a", "\u8bf7\u5148\u83b7\u53d6\u7b5b\u9009\u7ed3\u679c"); return
        db = self.config.get("v2ray_db", "")
        kw = self.kw_var.get().strip() or "edgetunnel"
        profiles = find_target_profiles(db, kw)
        if not profiles:
            messagebox.showerror("\u9519\u8bef", f"\u672a\u627e\u5230 '{kw}' \u7684\u6a21\u677f"); return
        template = profiles[0]
        n = len(self.filtered_records)
        if not messagebox.askyesno("\u786e\u8ba4", f"\u5bfc\u5165 {n} \u4e2a\u8282\u70b9\u5230 Codex_optimize?"): return
        try:
            bkp = backup_db(db, "backup")
            self._log(f"\u5df2\u5907\u4efd {Path(bkp).name}")
            sub_id = get_or_create_subscription(db, "Codex_optimize")
            pairs = [(r.ip, r.region_country or r.region_iata) for r in self.filtered_records]
            c = clone_profiles_from_template(db, template.index_id, sub_id, pairs)
            self._log(f"\u5df2\u5bfc\u5165 {c} \u4e2a\u8282\u70b9\u5230 Codex_optimize")
            msg = f"\u6210\u529f\u5bfc\u5165 {c} \u4e2a\u8282\u70b9" + NL + NL
            msg += "\u8bf7\u6253\u5f00 V2RayN \u624b\u52a8\u6d4b\u901f" + NL
            msg += "\u7136\u540e\u70b9\u51fb\u300c\u67e5\u770b\u5f85\u5220\u9664\u5217\u8868\u300d"
            messagebox.showinfo("\u5b8c\u6210", msg)
        except Exception as e:
            self._log(f"[\u9519\u8bef]\u5bfc\u5165\u5931\u8d25: {e}")

    def _on_restore(self):
        backups = list_backups("backup")
        if not backups:
            messagebox.showinfo("\u63d0\u793a", "\u6682\u65e0\u5907\u4efd\u6587\u4ef6"); return
        sel = self._choose_backup(backups)
        if sel is None: return
        try:
            backup_db(self.config["v2ray_db"], "backup")
            restore_backup(sel, self.config["v2ray_db"])
            self._log(f"\u5df2\u56de\u6eda\u81f3: {Path(sel).name}")
            messagebox.showinfo("\u5b8c\u6210", "\u5df2\u6062\u590d\u5907\u4efd\u3002\u8bf7\u91cd\u542f V2RayN")
        except Exception as e:
            self._log(f"[\u9519\u8bef]\u56de\u6eda\u5931\u8d25: {e}")

    def _choose_backup(self, backups):
        win = tk.Toplevel(self.root)
        win.title("\u9009\u62e9\u5907\u4efd\u6587\u4ef6"); win.geometry("520x280")
        lb = tk.Listbox(win, font=("Consolas", 10))
        lb.pack(fill="both", expand=True, padx=8, pady=8)
        for b in backups:
            name = Path(b).name
            sz = os.path.getsize(b)
            lb.insert("end", f"{name}  ({sz/1024:.0f} KB)")
        result = [None]
        def ok():
            idx = lb.curselection()
            if idx: result[0] = backups[idx[0]]
            win.destroy()
        f = tk.Frame(win); f.pack(pady=4)
        tk.Button(f, text="\u6062\u590d\u6b64\u5907\u4efd", command=ok).pack(side="left", padx=4)
        tk.Button(f, text="\u53d6\u6d88", command=win.destroy).pack(side="left", padx=4)
        win.transient(self.root); win.grab_set()
        self.root.wait_window(win)
        return result[0]

    def _on_pending(self):
        db = self.config.get("v2ray_db", "")
        if not db or not os.path.isfile(db):
            messagebox.showerror("\u9519\u8bef", "guiNDB.db \u8def\u5f84\u65e0\u6548"); return
        import sqlite3
        conn = sqlite3.connect(db)
        cur = conn.execute("SELECT Id FROM SubItem WHERE Remarks='Codex_optimize'")
        row = cur.fetchone()
        conn.close()
        if not row:
            messagebox.showinfo("\u63d0\u793a", "\u672a\u627e\u5230 Codex_optimize \u5206\u7ec4"); return
        profiles = [p for p in get_all_profiles(db) if p.sub_id == row[0]]
        if not profiles:
            messagebox.showinfo("\u63d0\u793a", "Codex_optimize \u5206\u7ec4\u4e2d\u6ca1\u6709\u8282\u70b9"); return
        speed_map = get_profile_speed(db)
        slow = []
        lines = []
        for p in profiles:
            delay, speed = speed_map.get(p.index_id, (0.0, 0.0))
            if speed > 0:
                label = "{:.1f} MB/s".format(speed)
                if speed < 1.0:
                    slow.append((p.index_id, p.remarks, speed))
            else:
                label = "\u672a\u6d4b\u8bd5"
            lines.append(f"{p.remarks:22s} delay {delay:6.0f}ms speed {label}")
        header = f"Codex_optimize: {len(profiles)} nodes" + NL + NL
        body = NL.join(lines)
        if not slow:
            messagebox.showinfo("\u8282\u70b9\u72b6\u6001", header + body + NL + NL + "\u6240\u6709\u8282\u70b9\u6b63\u5e38")
            return
        msg = header + NL + body + NL + NL + f"{len(slow)} slow nodes (<1 MB/s)"
        if messagebox.askyesno("\u5f85\u5220\u9664\u8282\u70b9", msg):
            try:
                conn = sqlite3.connect(db)
                ids = [(s[0],) for s in slow]
                conn.executemany("DELETE FROM ProfileItem WHERE IndexId=?", ids)
                conn.commit()
                conn.close()
                self._log(f"\u5df2\u5220\u9664 {len(slow)} \u4e2a\u8282\u70b9")
                messagebox.showinfo("\u5b8c\u6210", f"\u5df2\u5220\u9664 {len(slow)} \u4e2a\u8282\u70b9")
            except Exception as e:
                self._log(f"[\u9519\u8bef]\u5220\u9664\u5931\u8d25: {e}")

    def _parse_regions(self) -> list[str]:
        raw = self.region_var.get().strip()
        return [c.strip().upper() for c in raw.split(",") if c.strip()]

    # --- log / queue ---
    def _log(self, msg: str):
        self.msg_queue.put(msg)

    def _poll_msg_queue(self):
        while not self.msg_queue.empty():
            msg = self.msg_queue.get_nowait()
            self.log_text.configure(state="normal")
            self.log_text.insert("end", msg + "\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")
        self.root.after(200, self._poll_msg_queue)

    def _browse(self, key: str, var: tk.StringVar, ft: list):
        p = filedialog.askopenfilename(filetypes=ft)
        if p:
            var.set(p)
            self.config[key] = p
            self._save_config()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
