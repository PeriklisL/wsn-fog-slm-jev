# Έξυπνη Ενδιάμεση Αποθήκευση & Συγκέντρωση Δεδομένων WSN στην Άκρη του Δικτύου (SLM + JEV)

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
   REST endpoints λήψης επειγόντων συμβάντων (`/api/telemetry/urgent`), σημασιολογικών συνόψεων (`/api/telemetry/summary`) και στατιστικών (`/api/stats`).

![Τοπολογία 16 Κόμβων Cooja](overleaf_report/figures/fig1_topology.png)

---

## Κύρια Πειραματικά Αποτελέσματα (5 Seeds, 1,169 Πακέτα CoAP)

| Πολιτική | Κίνηση Backhaul (B) | Εξοικονόμηση | Καθυστέρηση Fog p50 | Ενέργεια Fog (J / 100 pkts) | F1-Score | Άμεση Προώθηση Κρίσιμων |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `Send-All` (Cloud) | 31,037 | 0.00% | < 0.05 ms | ~0.0 J | N/A | 100.0% |
| `Always-SLM` | ~13,900 | 55.21% | 1,449.7 ms | 2,355.3 J | 0.824 | 100.0% |
| `Heuristic + JEV` | 12,726 | 58.48% | 0.04 ms | 0.16 J | 1.000* | 100.0% |
| **`Hybrid SLM + JEV` (Προτεινόμενο)** | **13,447** | **56.13%** | **0.07 ms** | **677.7 J (-71.2%)** | **0.973** | **100.0%** |

![Σύγκριση Ablation 4 Πολιτικών](overleaf_report/figures/fig2_ablation_4panel.png)

---

## Δομή Αποθετηρίου

```text
├── wsn/                        # Κώδικας C Contiki-NG (CoAP CON + RPL + Energest) & Cooja (.csc / .js)
├── fog_node/                   # Υβριδικός SLM Engine (Qwen2.5-0.5B), VoI Evaluator & JEV Optimizer
├── cloud_mock/                 # FastAPI Cloud Ingestion Server
├── experiments/                # Πρωτόκολλο 5-seed ablation, logs Cooja & scripts παραγωγής γραφημάτων
├── scripts/                    # Wrapper scripts για Docker Contiki-NG & Cooja GUI/Headless
├── overleaf_report/            # Πλήρης Τεχνική Αναφορά σε LaTeX + BibTeX (έτοιμη για Overleaf)
├── overleaf_presentation/      # Διαφάνειες Παρουσίασης Beamer 16:9 (έτοιμες για Overleaf)
├── overleaf_report.zip         # Έτοιμο πακέτο Upload Project στο Overleaf (Αναφορά)
└── overleaf_presentation.zip   # Έτοιμο πακέτο Upload Project στο Overleaf (Παρουσίαση)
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
  .venv/bin/python fog_node/fog_agent.py --input wsn/COOJA.testlog --follow --mode hybrid_slm
  ```

### 4. Πλήρης Αναπαραγωγή Πειραμάτων (5 Seeds Ablation + Γραφήματα)
```bash
.venv/bin/python experiments/run_multi_seed.py
.venv/bin/python experiments/generate_report_figures.py
```
