# Έξυπνη Ενδιάμεση Αποθήκευση & Συγκέντρωση Δεδομένων WSN στην Άκρη του Δικτύου (SLM + JEV)

[![Launch Live 3D Studio](https://img.shields.io/badge/%E2%96%B6%20Launch%20Live%203D%20Studio-38BDF8?style=for-the-badge&logoColor=0B1120)](https://periklisl.github.io/wsn-fog-slm-jev/)

**Ζωντανή 3D Προσομοίωση (GitHub Pages):** https://periklisl.github.io/wsn-fog-slm-jev/

[![3D WebGL WSN-Fog-SLM Studio](studio/assets/preview.png)](https://periklisl.github.io/wsn-fog-slm-jev/)

**Προαιρετική Εργασία Μαθήματος «Δίκτυα ΙΙ» (2026–2027) — Θέμα 3**  
*Smart Edge Caching & Semantic Aggregation for Multi-Hop WSNs using Small Language Models (`Qwen2.5-0.5B-Instruct`) and Joint Energy-Value (`JEV`) Decision Optimization.*

---

## Αρχιτεκτονική Συστήματος

Το σύστημα αποτελείται από 3 επίπεδα:
1. **WSN Tier (`wsn/` — Contiki-NG & Cooja):**  
   Δίκτυο **16 κόμβων πολλαπλών αλμάτων (2-hop RPL-Lite MRHOF / 6LoWPAN / IEEE 802.15.4 Ch. 26)** με αξιόπιστη μετάδοση επιπέδου εφαρμογής **`CoAP CON POST /telemetry`** και ενσωματωμένη ενεργειακή καταγραφή **`Energest`**.
2. **Fog Agent Tier (`fog_node/` — Python + `llama.cpp`):**  
   Υβριδικός πράκτορας που συνδυάζει ταχύτατη στατιστική πύλη καινοτομίας (`0.07 ms`) με τοπικό κβαντισμένο SLM **`Qwen2.5-0.5B-Instruct (Q4_K_M)`** για παραγωγή δυναμικού δείκτη **Value of Information ($\nu_k \in [0,1]$)** και σημασιολογική σύνοψη παραθύρων, τροφοδοτώντας τον βελτιστοποιητή **JEV** (`CACHE`, `SUMMARIZE`, `DIRECT_FORWARD`).
3. **Cloud Ingestion Backend (`cloud_mock/` — FastAPI):**  
   REST endpoints λήψης επειγόντων συμβάντων (`/api/telemetry/urgent`), σημασιολογικών συνόψεων (`/api/telemetry/summary`), στατιστικών (`/api/stats`) και ζωντανής ροής αποφάσεων (`/api/live`) για το 3D WebGL Studio (`/studio/`).
4. **3D WebGL & 2D Interactive Studio (`studio/` — Zero-Dependency ES Modules):**  
   Διαδραστικό περιβάλλον τρισδιάστατης (WebGL) και δισδιάστατης (2D CAD/Cooja) οπτικοποίησης που παρουσιάζει σε πραγματικό χρόνο:
   - **(1) Τοπολογία & Πακέτα CoAP:** Όλες τις τοπολογίες Cooja (`16-Node UDGM`, `1.000 m²` και `10.000 m² / 28-Node` βιομηχανικά εργοστάσια με 3D τοίχους πυρασφάλειας, ψυχρή αποθήκη, χαλύβδινα CNC και Cooja MRM 2.4 GHz RSSI ray-tracing heatmap), το δυναμικό δέντρο δρομολόγησης RPL (1–7 άλματα) και τα πακέτα CoAP σε κίνηση.
   - **(2) Αποφάσεις Fog (SLM + JEV):** Τον δυναμικό δείκτη $\nu_k \in [0,1]$, την πύλη καινοτομίας (`0.07 ms`) έναντι κλήσεων `Qwen2.5-0.5B-Instruct`, τις μπάρες ωφέλειας $U(a)$, τον δακτύλιο τοπικής μνήμης Fog Cache (`8 slots`), χρωματισμό δεσμών (`CACHE`, `SUMMARIZE`, `DIRECT_FORWARD`) και ζωντανή έγχυση βλαβών (θερμικό σοκ / κραδασμός) από οποιονδήποτε κόμβο.
   - **(3) Ζωντανά Γραφήματα & Πειραματικά Αποτελέσματα:** Διπλή λειτουργία **Cooja Log Replay** (`3.127` πραγματικά πακέτα από 9 αρχεία `.testlog`) ή **Live FastAPI Stream** (`/api/live`), συν ενσωματωμένο πίνακα αποτελεσμάτων 5-seed ablation και σύγκρισης εργοστασίων Open vs Walled.

![Τοπολογία 16 Κόμβων Cooja](experiments/topology_16motes.png)

---

## Κύρια Πειραματικά Αποτελέσματα (5 Seeds, 1,169 Πακέτα CoAP)

| Πολιτική | Κίνηση Backhaul (B) | Εξοικονόμηση | Καθυστέρηση Fog p50 | Ενέργεια Fog (J / 100 pkts) | F1-Score | Άμεση Προώθηση Κρίσιμων |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Send-All` (Cloud) | 31,037 | 0.00% | < 0.05 ms | ~0.0 J | N/A | 100.0% |
| `Always-SLM` | ~13,900 | 55.21% | 1,449.7 ms | 2,355.3 J | 0.824 | 100.0% |
| `Heuristic + JEV` | 12,726 | 58.48% | 0.04 ms | 0.16 J | 1.000* | 100.0% |
| **`Hybrid SLM + JEV` (Προτεινόμενο)** | **13,447** | **56.13%** | **0.07 ms** | **677.7 J (-71.2%)** | **0.973** | **100.0%** |

![Σύγκριση Ablation 4 Πολιτικών](experiments/ablation_comparison.png)

---

## Δομή Αποθετηρίου

```text
├── wsn/                        # Κώδικας C Contiki-NG (CoAP CON + RPL + Energest) & Cooja (.csc / .js)
├── fog_node/                   # Υβριδικός SLM Engine (Qwen2.5-0.5B), VoI Evaluator & JEV Optimizer
├── cloud_mock/                 # FastAPI Cloud Ingestion Server & Live 3D Studio Host (/studio/)
├── studio/                     # Zero-dependency 3D WebGL & 2D Studio οπτικοποίησης WSN-Fog-SLM-Cloud
├── experiments/                # Πρωτόκολλο 5-seed ablation, logs Cooja & scripts παραγωγής γραφημάτων
└── scripts/                    # Wrapper scripts για Docker Contiki-NG & Cooja GUI/Headless
```

---

## Οδηγίες Εγκατάστασης & Εκτέλεσης

### 1. Περιβάλλον Python & Λήψη Κβαντισμένου SLM (`Qwen2.5-0.5B-Instruct`)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Αυτόματη λήψη του Qwen2.5-0.5B-Instruct (Q4_K_M, ~491 MB) στον φάκελο models/
python3 -c "from huggingface_hub import hf_hub_download; hf_hub_download(repo_id='Qwen/Qwen2.5-0.5B-Instruct-GGUF', filename='qwen2.5-0.5b-instruct-q4_k_m.gguf', local_dir='models')"
```

### 2. Contiki-NG & Cooja (μέσω Docker)
```bash
docker pull contiker/contiki-ng:latest
git clone --depth 1 --recurse-submodules https://github.com/contiki-ng/contiki-ng.git
./scripts/run_contiki.sh "cd /home/user/contiki-ng/tools/cooja && ./gradlew jar"
```

### 3. Ζωντανή Επίδειξη (Live Demo σε 3 Τερματικά)
- **Τερματικό 1 (Cloud Server):**
  ```bash
  .venv/bin/uvicorn cloud_mock.server:app --port 8000
  ```
- **Τερματικό 2 (Cooja 16-Mote WSN Simulation):**
  ```bash
  ./scripts/run_cooja.sh          # GUI mode (άνοιγμα του wsn/simulation.csc)
  # ή headless:
  ./scripts/run_contiki.sh "java -Xshare:off -jar /home/user/contiki-ng/tools/cooja/build/libs/cooja.jar --no-gui /workspace/wsn/simulation.csc"
  ```
- **Τερματικό 3 (Live Streaming Fog SLM + JEV Agent):**
  ```bash
  .venv/bin/python fog_node/fog_agent.py wsn/COOJA.testlog --follow --mode hybrid_slm
  ```

### 4. Πλήρης Αναπαραγωγή Πειραμάτων (5 Seeds Ablation + Γραφήματα)
```bash
.venv/bin/python experiments/run_multi_seed.py
.venv/bin/python experiments/generate_report_figures.py
```

### 5. Εκτέλεση 3D WebGL & 2D WSN-Fog-SLM Studio
Το `studio/` δεν έχει καμία εξωτερική εξάρτηση (pure WebGL + HTML5 Canvas ES modules) και εκτελείται είτε αυτόνομα (Replay Mode πάνω στα 9 πραγματικά Cooja logs) είτε συνδεδεμένο ζωντανά με τον FastAPI server:

- **Επιλογή Α — Μέσω του FastAPI Cloud Server (Live & Replay):**
  ```bash
  .venv/bin/uvicorn cloud_mock.server:app --port 8000
  # Άνοιγμα στον browser: http://127.0.0.1:8000/studio/
  ```
- **Επιλογή Β — Αυτόνομα χωρίς backend (Zero-Dependency Replay & Interactive Fault Injection):**
  ```bash
  python3 -m http.server 8080 --directory studio
  # Άνοιγμα στον browser: http://127.0.0.1:8080/
  ```

### 6. Εκτέλεση σε Windows μέσω WSL2 & Γραφικού Περιβάλλοντος (WSLg GUI)
Υποστηρίζεται πλήρης εγγενής εκτέλεση σε **Windows 11 / WSL2 (Ubuntu)** με **παράθυρο γραφικού ελέγχου (WSLg Control Center)** και **παράθυρο Cooja Simulator GUI** απευθείας στην επιφάνεια εργασίας των Windows (χωρίς ανάγκη εξωτερικού X-Server ή Docker):

```bash
# 1. Αυτόματη αρχική εγκατάσταση σε ~/wsn-fog-slm-jev (Python .venv, Qwen2.5-0.5B, Contiki-NG & Cooja JAR)
bash ./scripts/setup_wsl.sh

# 2. Εκκίνηση του Γραφικού Κέντρου Ελέγχου (Cloud FastAPI + 3D Studio + Cooja GUI + Live Fog SLM)
bash ./scripts/run_wsl_gui.sh
```
*(Ή απευθείας από τα Windows με διπλό κλικ στο `scripts\launch_wsl_gui.bat`.)*
