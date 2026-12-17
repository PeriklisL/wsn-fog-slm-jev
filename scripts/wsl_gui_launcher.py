"""
WSLg Graphical Control Center for WSN-Fog-SLM-JEV (Tkinter Desktop GUI)
Orchestrates:
  1. Cloud Ingestion FastAPI Server (:8000) + Live 3D WebGL Studio (/studio/)
  2. Cooja WSN Simulator GUI (native WSLg Java Swing window) or Headless run
  3. Live Streaming Fog SLM + JEV Agent (Qwen2.5-0.5B-Instruct + JEV Optimizer)
"""

import glob
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
import webbrowser

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VENV_PY = os.path.join(ROOT_DIR, ".venv", "bin", "python")
if not os.path.exists(VENV_PY):
    VENV_PY = sys.executable

COOJA_DIR = os.path.join(ROOT_DIR, "contiki-ng", "tools", "cooja")
COOJA_LOG = os.path.join(COOJA_DIR, "COOJA.testlog")


def _find_cooja_java() -> str | None:
    """Finds JDK 25+ (e.g. Gradle-downloaded Temurin 25) before falling back to system java."""
    patterns = [
        os.path.expanduser("~/.gradle/jdks/*25*/bin/java"),
        os.path.expanduser("~/.gradle/jdks/*/bin/java"),
        "/usr/lib/jvm/java-25-*/bin/java",
    ]
    for pat in patterns:
        for path in sorted(glob.glob(pat)):
            if os.access(path, os.X_OK):
                return path
    return shutil.which("java")

SCENARIOS = [
    ("56,000 m² Εργοστάσιο + EV Chargers & Outdoor IoT 80 Κόμβων (350×160m)", "wsn/simulation_factory_site_walls_350x160.csc", "experiments/logs/factory_site_walls_350x160.testlog"),
    ("56,000 m² Ανοιχτό Πεδίο 80 Κόμβων Χωρίς Τοίχους (350×160m)", "wsn/simulation_factory_site_open_350x160.csc", "experiments/logs/factory_site_open_350x160.testlog"),
    ("16-Node Multi-Hop UDGM (wsn/simulation.csc)", "wsn/simulation.csc", "experiments/logs/seed_101.testlog"),
    ("1,000 m² Εργοστάσιο με Τοίχους MRM (40×25m)", "wsn/simulation_factory_walls_1000sqm.csc", "experiments/logs/factory_walls_1000sqm.testlog"),
    ("1,000 m² Ανοιχτό Εργοστάσιο MRM (40×25m)", "wsn/simulation_factory_open_1000sqm.csc", "experiments/logs/factory_open_1000sqm.testlog"),
    ("10,000 m² Εργοστάσιο 28 Κόμβων με Τοίχους (200×50m)", "wsn/simulation_factory_walls_200x50.csc", "experiments/logs/factory_walls_200x50.testlog"),
    ("10,000 m² Ανοιχτό Εργοστάσιο 28 Κόμβων (200×50m)", "wsn/simulation_factory_open_200x50.csc", "experiments/logs/factory_open_200x50.testlog"),
]


class WSLControlCenterGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("WSN-Fog-SLM-JEV — WSL2 Graphical Control Center")
        self.root.geometry("980x660")
        self.root.configure(bg="#0b1222")

        self.procs: dict[str, subprocess.Popen] = {}
        self.log_q: "queue.Queue[tuple[str, str]]" = queue.Queue()

        self.scenario_var = tk.StringVar(value=SCENARIOS[0][0])
        self.mode_var = tk.StringVar(value="hybrid_slm")
        self.status_cloud = tk.StringVar(value="● Cloud (:8000): Offline")
        self.status_cooja = tk.StringVar(value="● Cooja WSN: Idle")
        self.status_fog = tk.StringVar(value="● Fog SLM+JEV: Idle")

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_logs()

    def _build_ui(self) -> None:
        hdr = tk.Frame(self.root, bg="#0f1a30", padx=16, pady=12)
        hdr.pack(fill="x")
        tk.Label(
            hdr,
            text="📡 WSN-Fog-SLM-JEV | WSL2 & WSLg Graphical Control Center",
            fg="#f8fafc",
            bg="#0f1a30",
            font=("DejaVu Sans", 13, "bold"),
        ).pack(anchor="w")
        tk.Label(
            hdr,
            text=f"Workspace: {ROOT_DIR}  •  Contiki-NG / Cooja GUI  •  Qwen2.5-0.5B-Instruct  •  3D WebGL Studio",
            fg="#94a3b8",
            bg="#0f1a30",
            font=("DejaVu Sans", 9),
        ).pack(anchor="w", pady=(2, 0))

        # Status pills bar
        st_bar = tk.Frame(self.root, bg="#091020", padx=16, pady=7)
        st_bar.pack(fill="x")
        self.lbl_cloud = tk.Label(st_bar, textvariable=self.status_cloud, fg="#94a3b8", bg="#091020", font=("DejaVu Sans Mono", 10, "bold"))
        self.lbl_cloud.pack(side="left", padx=(0, 24))
        self.lbl_cooja = tk.Label(st_bar, textvariable=self.status_cooja, fg="#94a3b8", bg="#091020", font=("DejaVu Sans Mono", 10, "bold"))
        self.lbl_cooja.pack(side="left", padx=(0, 24))
        self.lbl_fog = tk.Label(st_bar, textvariable=self.status_fog, fg="#94a3b8", bg="#091020", font=("DejaVu Sans Mono", 10, "bold"))
        self.lbl_fog.pack(side="left")

        # Selectors row
        cfg = tk.Frame(self.root, bg="#101a2f", padx=16, pady=10)
        cfg.pack(fill="x", padx=12, pady=(10, 6))

        tk.Label(cfg, text="Τοπολογία Cooja:", fg="#cbd5e1", bg="#101a2f", font=("DejaVu Sans", 10, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8))
        cb_sc = ttk.Combobox(cfg, textvariable=self.scenario_var, values=[s[0] for s in SCENARIOS], state="readonly", width=50)
        cb_sc.grid(row=0, column=1, sticky="w", padx=(0, 18))

        tk.Label(cfg, text="Πολιτική Fog:", fg="#cbd5e1", bg="#101a2f", font=("DejaVu Sans", 10, "bold")).grid(row=0, column=2, sticky="w", padx=(0, 8))
        cb_md = ttk.Combobox(cfg, textvariable=self.mode_var, values=["hybrid_slm", "heuristic", "always_slm"], state="readonly", width=15)
        cb_md.grid(row=0, column=3, sticky="w")

        # Action Buttons Grid
        btns = tk.Frame(self.root, bg="#0b1222", padx=12, pady=4)
        btns.pack(fill="x")

        def mk_btn(parent: tk.Widget, text: str, bg: str, fg: str, cmd) -> tk.Button:
            return tk.Button(
                parent,
                text=text,
                bg=bg,
                fg=fg,
                activebackground=bg,
                activeforeground="#ffffff",
                relief="flat",
                padx=12,
                pady=8,
                font=("DejaVu Sans", 9, "bold"),
                cursor="hand2",
                command=cmd,
            )

        row1 = tk.Frame(btns, bg="#0b1222")
        row1.pack(fill="x", pady=3)
        mk_btn(row1, "☁ 1. Εκκίνηση Cloud FastAPI (:8000)", "#1d4ed8", "#f8fafc", self.start_cloud).pack(side="left", padx=4)
        mk_btn(row1, "🌐 2. Άνοιγμα 3D WebGL Studio (Browser)", "#0284c7", "#f8fafc", self.open_3d_studio).pack(side="left", padx=4)
        mk_btn(row1, "📡 3. Άνοιγμα Cooja GUI (WSLg Παράθυρο)", "#0f766e", "#f8fafc", self.start_cooja_gui).pack(side="left", padx=4)
        mk_btn(row1, "⚡ Cooja Headless", "#334155", "#e2e8f0", self.start_cooja_headless).pack(side="left", padx=4)

        row2 = tk.Frame(btns, bg="#0b1222")
        row2.pack(fill="x", pady=3)
        mk_btn(row2, "🧠 4. Live Fog SLM+JEV Agent (--follow Cooja)", "#6d28d9", "#f8fafc", self.start_fog_live).pack(side="left", padx=4)
        mk_btn(row2, "▶ Δοκιμή Fog σε Έτοιμο Log (Χωρίς Cooja)", "#4338ca", "#f8fafc", self.start_fog_batch).pack(side="left", padx=4)
        mk_btn(row2, "⏹ Τερματισμός Όλων", "#b91c1c", "#fef2f2", self.stop_all).pack(side="right", padx=4)

        # Live Console Output
        log_frame = tk.Frame(self.root, bg="#060b16", padx=12, pady=8)
        log_frame.pack(fill="both", expand=True)

        self.txt = tk.Text(
            log_frame,
            bg="#060b16",
            fg="#e2e8f0",
            insertbackground="#38bdf8",
            font=("DejaVu Sans Mono", 9),
            wrap="word",
            relief="flat",
            padx=10,
            pady=8,
        )
        sb = tk.Scrollbar(log_frame, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.txt.pack(side="left", fill="both", expand=True)

        self.txt.tag_config("CLOUD", foreground="#38bdf8")
        self.txt.tag_config("COOJA", foreground="#2dd4bf")
        self.txt.tag_config("FOG", foreground="#c084fc")
        self.txt.tag_config("SYS", foreground="#facc15")

        self._append_log("SYS", "Έτοιμο! Βήματα Ζωντανού Demo:\n"
                               "  1) Πάτα [1. Εκκίνηση Cloud FastAPI]\n"
                               "  2) Πάτα [2. Άνοιγμα 3D WebGL Studio] (και επίλεξε 'Live FastAPI Stream' στο Studio)\n"
                               "  3) Πάτα [3. Άνοιγμα Cooja GUI] -> πάτα 'Start' στο παράθυρο του Cooja (ή τρέξε 'Δοκιμή Fog σε Έτοιμο Log')\n"
                               "  4) Πάτα [4. Live Fog SLM+JEV Agent] για ζωντανή αξιολόγηση με Qwen2.5-0.5B!\n")

    def _get_selected_scenario(self) -> tuple[str, str, str]:
        val = self.scenario_var.get()
        for item in SCENARIOS:
            if item[0] == val:
                return item
        return SCENARIOS[0]

    def _append_log(self, tag: str, line: str) -> None:
        self.txt.insert("end", f"[{tag}] {line}" if not line.startswith("[") else line, tag)
        if not line.endswith("\n"):
            self.txt.insert("end", "\n", tag)
        self.txt.see("end")

    def _spawn(self, key: str, cmd: list[str], cwd: str = ROOT_DIR, env_extra: dict | None = None) -> None:
        self._kill_proc(key)
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["_JAVA_AWT_WM_NONREPARENTING"] = "1"
        env.setdefault("DISPLAY", ":0")
        if env_extra:
            env.update(env_extra)

        proc = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            preexec_fn=os.setsid,
        )
        self.procs[key] = proc

        def reader() -> None:
            assert proc.stdout is not None
            for line in proc.stdout:
                self.log_q.put((key, line))
            rc = proc.wait()
            self.log_q.put(("SYS", f"Η διεργασία {key} ολοκληρώθηκε (exit={rc}).\n"))

        threading.Thread(target=reader, daemon=True).start()

    def _kill_proc(self, key: str) -> None:
        proc = self.procs.pop(key, None)
        if proc and proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except Exception:
                proc.terminate()

    def start_cloud(self) -> None:
        self._append_log("SYS", "Εκκίνηση FastAPI Cloud Server στο http://127.0.0.1:8000 ...")
        self._spawn("CLOUD", [VENV_PY, "-m", "uvicorn", "cloud_mock.server:app", "--host", "127.0.0.1", "--port", "8000"])
        self.status_cloud.set("● Cloud (:8000): Online")
        self.lbl_cloud.configure(fg="#10b981")

    def open_3d_studio(self) -> None:
        if "CLOUD" not in self.procs or self.procs["CLOUD"].poll() is not None:
            self.start_cloud()
            time.sleep(0.9)
        url = "http://127.0.0.1:8000/studio/"
        self._append_log("SYS", f"Άνοιγμα 3D WebGL Studio στον browser: {url}")
        if shutil.which("cmd.exe"):
            subprocess.Popen(["cmd.exe", "/c", "start", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif shutil.which("wslview"):
            subprocess.Popen(["wslview", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            webbrowser.open(url)

    def start_cooja_gui(self) -> None:
        _, csc_rel, _ = self._get_selected_scenario()
        csc_abs = os.path.join(ROOT_DIR, csc_rel)
        self._append_log("SYS", f"Εκκίνηση παραθύρου Cooja GUI (WSLg) για: {csc_rel}")
        self._spawn("COOJA", ["bash", os.path.join(ROOT_DIR, "scripts", "run_cooja.sh"), csc_abs])
        self.status_cooja.set("● Cooja WSN: GUI Running")
        self.lbl_cooja.configure(fg="#2dd4bf")

    def start_cooja_headless(self) -> None:
        _, csc_rel, _ = self._get_selected_scenario()
        csc_abs = os.path.join(ROOT_DIR, csc_rel)
        cooja_jar = os.path.join(COOJA_DIR, "build", "libs", "cooja.jar")
        java_bin = _find_cooja_java()
        self._append_log("SYS", f"Εκτέλεση Cooja Headless (--no-gui) για: {csc_rel}")
        if os.path.exists(cooja_jar) and java_bin:
            java_home = os.path.dirname(os.path.dirname(java_bin))
            env_extra = {"JAVA_HOME": java_home, "PATH": f"{os.path.dirname(java_bin)}:{os.environ.get('PATH', '')}"}
            self._spawn("COOJA", [java_bin, "-Xshare:off", "-Xmx2G", "-jar", cooja_jar, "--no-gui", "--autostart", csc_abs], cwd=COOJA_DIR, env_extra=env_extra)
        else:
            self._spawn(
                "COOJA",
                ["bash", os.path.join(ROOT_DIR, "scripts", "run_contiki.sh"),
                 f"cd /home/user/contiki-ng/tools/cooja && java -Xshare:off -jar build/libs/cooja.jar --no-gui --autostart /home/user/workspace/{csc_rel}"],
            )
        self.status_cooja.set("● Cooja WSN: Headless")
        self.lbl_cooja.configure(fg="#38bdf8")

    def start_fog_live(self) -> None:
        os.makedirs(COOJA_DIR, exist_ok=True)
        if not os.path.exists(COOJA_LOG):
            open(COOJA_LOG, "a", encoding="utf-8").close()
        mode = self.mode_var.get()
        self._append_log("SYS", f"Εκκίνηση Live Fog Agent (mode={mode}, --follow {COOJA_LOG})...")
        self._spawn("FOG", [VENV_PY, "fog_node/fog_agent.py", COOJA_LOG, "--mode", mode, "--follow"])
        self.status_fog.set(f"● Fog ({mode}): Live --follow")
        self.lbl_fog.configure(fg="#c084fc")

    def start_fog_batch(self) -> None:
        _, _, sample_log = self._get_selected_scenario()
        log_abs = os.path.join(ROOT_DIR, sample_log)
        mode = self.mode_var.get()
        self._append_log("SYS", f"Εκτέλεση Fog Agent (mode={mode}) πάνω στο {sample_log} ...")
        self._spawn("FOG", [VENV_PY, "fog_node/fog_agent.py", log_abs, "--mode", mode])
        self.status_fog.set(f"● Fog ({mode}): Processing Log")
        self.lbl_fog.configure(fg="#c084fc")

    def stop_all(self) -> None:
        for k in list(self.procs.keys()):
            self._kill_proc(k)
        self.status_cloud.set("● Cloud (:8000): Offline")
        self.status_cooja.set("● Cooja WSN: Idle")
        self.status_fog.set("● Fog SLM+JEV: Idle")
        self.lbl_cloud.configure(fg="#94a3b8")
        self.lbl_cooja.configure(fg="#94a3b8")
        self.lbl_fog.configure(fg="#94a3b8")
        self._append_log("SYS", "Όλες οι διεργασίες τερματίστηκαν.")

    def _poll_logs(self) -> None:
        try:
            while True:
                tag, line = self.log_q.get_nowait()
                self._append_log(tag, line)
        except queue.Empty:
            pass
        self.root.after(80, self._poll_logs)

    def _on_close(self) -> None:
        self.stop_all()
        self.root.destroy()


if __name__ == "__main__":
    app_root = tk.Tk()
    WSLControlCenterGUI(app_root)
    app_root.mainloop()
