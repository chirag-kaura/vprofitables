# Vprofitables V2-Hyper — 100% Cardless 24×7 Cloud Deployment Guide (Path C)

**No credit card. No debit card. ₹0 forever.**  
Run your live **Vprofitables V2-Hyper** web app (`16 GB RAM` Free Docker) on **HuggingFace Spaces**, store your **`253 MB` Silver Parquet Lakehouse + `167 MB` Gold `V-Tensor`** in a **Private HuggingFace Dataset**, and run automated **`08:45 / 15:45 / 21:00 IST`** ingestion via **GitHub Actions**—so you can open your live dashboard on your phone or any browser even when your laptop is shut down.

---

## Architecture (Zero Card Required)

```text
Your Phone / Tablet / Any Browser (HTTPS Private Login)
        │
        ▼
┌────────────────────────────────────────────────────────────────────────┐
│  HuggingFace Space (Private · Free 2 vCPU / 16 GB RAM / 50 GB Disk)    │
│  Single Docker Container (Port 7860, non-root uid=1000)                │
│    ├── Caddy Edge (:7860) -> Code-Split React SPA + /api/* + /ws/*     │
│    ├── FastAPI V-Hyper (:5050) -> DuckDB + V-Tensor + L1 Cache + WS    │
│    └── Legacy Bridge (:5051) -> app.py                                 │
└───────────────────────────────▲────────────────────────────────────────┘
                                │ Boot pull & zero-downtime POST /hf/reload
┌───────────────────────────────┴────────────────────────────────────────┐
│  Private HuggingFace Dataset (50+ GB Free · Xet Chunk Deduplication)   │
│    ├── data_lake/silver/*.parquet (253 MB Zstd Silver Lakehouse)       │
│    ├── data_lake/gold/v_tensor_*  (167 MB Gold Float32 Cube)           │
│    └── market_data_v2.db          (SQLite Master DB)                   │
└───────────────▲───────────────────────────────────────▲────────────────┘
                │                                       │
   GitHub Actions Cron (Laptop OFF)        Local Windows Tasks (Path A)
   08:45 / 15:45 / 21:00 IST               08:45 / 15:45 / 21:00 IST
   + Keep-Alive Ping (Space never sleeps)  Residential Indian IP NSE Sync
```

---

## 5-Minute Zero-Card Setup

### Step 1 — Create Free HuggingFace Account & Write Token (1 min)
1. Sign up free at **[huggingface.co/join](https://huggingface.co/join)** (no card required).
2. Create a **Write** access token at **[huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)** (`New token → Write`, copy `hf_...`).

### Step 2 — 1-Click Deploy from Windows PowerShell (3 min)
Open PowerShell inside `d:\VPROFITABLES\vprofitables` and run:

```powershell
$env:HF_TOKEN = "hf_YOUR_WRITE_TOKEN_HERE"
.\deploy\hf_space\deploy_to_hf_space.ps1 -HfUsername "YOUR_HF_USERNAME"
```

What this single script does automatically:
1. Creates your **Private HuggingFace Dataset** (`YOUR_HF_USERNAME/vprofitables-lakehouse`) and uploads your `data_lake/` + `market_data_v2.db`.
2. Creates your **Private HuggingFace Docker Space** (`YOUR_HF_USERNAME/vprofitables-v2-hyper`) on **16 GB RAM Free CPU Basic**.
3. Injects `HF_TOKEN`, `HF_DATASET_REPO`, and a generated `HF_SYNC_SECRET` into Space Secrets automatically.
4. Prints your live **Direct App URL** (`https://<your-username>-vprofitables-v2-hyper.hf.space/#/my-dashboard`) and your **`HF_SYNC_SECRET`**!

Wait ~3–5 minutes for the initial Docker build on HuggingFace to turn green (`Running`), then open that URL on your phone!

### Step 3 — Enable Automated Cloud IST Cron Jobs on GitHub Actions (1 min)
Push this repository to a **Private GitHub Repository**, then go to:  
**GitHub Repo → Settings → Secrets and variables → Actions → New repository secret** and add these **4 secrets**:

| GitHub Secret Name | Value |
| :--- | :--- |
| `HF_TOKEN` | Your HuggingFace Write token (`hf_...`) |
| `HF_DATASET_REPO` | `YOUR_HF_USERNAME/vprofitables-lakehouse` |
| `HF_SPACE_URL` | `https://<your-username>-vprofitables-v2-hyper.hf.space` |
| `HF_SYNC_SECRET` | The secret printed by `deploy_to_hf_space.ps1` |

Done! GitHub Actions now runs automatically at **08:45 IST**, **15:45 IST**, and **21:00 IST** every day (even while your laptop is shut down), pushes updated Silver Parquet + Gold `V-Tensor` to your Private HF Dataset, and sends a zero-downtime hot-reload + keep-alive ping to your live HuggingFace Space.

---

## Optional Bonus: Seamless Residential NSE Sync from Your Laptop (Path A + Path C)

Because NSE India (`nseindia.com`) occasionally rate-limits US cloud IPs on GitHub Actions, you can optionally add those same 4 lines to your local `d:\VPROFITABLES\vprofitables\.env`:

```env
HF_TOKEN=hf_YOUR_WRITE_TOKEN_HERE
HF_DATASET_REPO=YOUR_HF_USERNAME/vprofitables-lakehouse
HF_SPACE_URL=https://<your-username>-vprofitables-v2-hyper.hf.space
HF_SYNC_SECRET=<same_secret>
```

Whenever your Windows laptop runs its already-scheduled `08:45 / 15:45 / 21:00 IST` tasks, [update_all.py](file:///d:/VPROFITABLES/vprofitables/update_all.py) will automatically push your 100%-reliable Indian residential NSE data (`SEBI PIT Insiders`, `Bhavcopy`, `Official Flows`) to your Private HF Dataset and hot-reload your phone dashboard in ~15 seconds!
