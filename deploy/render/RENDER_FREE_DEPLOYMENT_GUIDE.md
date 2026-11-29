# Vprofitables V2-Hyper — 100% Cardless Render Free Deployment Guide

**Zero credit card. Zero debit card. ₹0 forever. Hosted in Singapore (<60 ms to India).**

Your **`kaurachirag/vprofitables-lakehouse`** Private HuggingFace Dataset is **already uploaded**! Follow these 4 steps to put Vprofitables live on your phone in ~5 minutes:

---

## Step 1 — Push Your Fresh Gold Snapshot to `kaurachirag/vprofitables-lakehouse` (15 seconds)

First, rotate your exposed HuggingFace token (create a new **Write** token at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens) and revoke the old one), then upload the compact `<1 MB` Gold Snapshot from PowerShell:

```powershell
cd d:\VPROFITABLES\vprofitables
$env:HF_TOKEN = "hf_YOUR_NEW_WRITE_TOKEN"
$env:HF_DATASET_REPO = "kaurachirag/vprofitables-lakehouse"
python -X utf8 deploy\render\build_cloud_snapshots.py
python -X utf8 deploy\hf_space\sync_hf_lakehouse.py --push
```

---

## Step 2 — Push Code to Your Private GitHub Repository

Commit and push this repository (including `render.yaml`, `deploy/render/`, and `.github/workflows/vprofitables_ist_sync.yml`) to GitHub.
*(Your `.gitignore` already keeps `market_data_v2.db` and `data_lake/` out of Git—they live in your Private HuggingFace Dataset!)*

---

## Step 3 — Deploy Free on Render (Zero Card Required!)

1. Sign up free at **[dashboard.render.com](https://dashboard.render.com/)** using **"Sign in with GitHub"** *(no credit card or debit card required)*.
2. Click **`New +` → `Blueprint`** (or **`Web Service`**).
3. Select your **Vprofitables** GitHub repository — Render automatically reads **`render.yaml`** (`plan: free`, `region: singapore`, Docker runtime).
4. Fill in the 2 prompted secret values:
   - **`HF_TOKEN`**: Paste your new HuggingFace Write token (`hf_...`)
   - **`V2_ACCESS_PASSWORD`**: Pick any personal password you want to lock your phone URL *(leave blank if you don't want a login popup)*
5. Click **`Apply / Create Web Service`**.
6. Wait ~3 minutes for Render to build the Docker image and show **`Live`**!
7. Copy your live HTTPS URL (e.g. `https://vprofitables-v2-hyper.onrender.com`) and open **`https://vprofitables-v2-hyper.onrender.com/#/my-dashboard`** on your phone!

---

## Step 4 — Enable Automated 08:45 / 15:45 / 21:00 IST Updates (Laptop Shut Down)

In your GitHub Repository → **Settings → Secrets and variables → Actions → New repository secret**, add:

| GitHub Secret | Value |
| :--- | :--- |
| `HF_TOKEN` | Your new HuggingFace Write token (`hf_...`) |
| `HF_DATASET_REPO` | `kaurachirag/vprofitables-lakehouse` |
| `HF_SPACE_URL` | `https://vprofitables-v2-hyper.onrender.com` *(your live Render URL)* |
| `HF_SYNC_SECRET` | Copy the auto-generated `HF_SYNC_SECRET` from Render Dashboard → Environment |

### Optional: Keep Render Awake During Market Hours (Zero 30s Cold Start)
Render Free spins down after 15 minutes of inactivity and wakes automatically in ~25 seconds on visit. To keep it **instantly warm during Indian market hours (08:45–16:00 IST)**:
- Create a free account at **[uptimerobot.com](https://uptimerobot.com/)** (no card) and add an HTTP monitor pinging `https://vprofitables-v2-hyper.onrender.com/api/v2/platform/health` every **10 minutes**.
