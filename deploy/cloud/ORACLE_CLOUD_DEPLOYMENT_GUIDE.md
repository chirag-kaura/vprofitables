# Vprofitables V2-Hyper — Lifetime Free 24×7 Cloud Deployment Guide (Path B)

Deploy **Vprofitables V2-Hyper** to **Oracle Cloud Always Free (Mumbai or Hyderabad)** so you can open your live trading dashboard from **any phone, tablet, or laptop on earth over HTTPS**, with automated `08:45 / 15:45 / 21:00 IST` data ingestion running **even while your Windows laptop is completely shut down**—at **₹0 / month forever**.

---

## Architecture Overview

```text
Your Phone / Tablet / Laptop (Anywhere in the World)
        │  HTTPS + Email OTP Login (Cloudflare Zero Trust)
        ▼
  Cloudflare Edge Network (Free Global TLS, DDoS Shield, Zero Open Ports)
        │  Encrypted Outbound Tunnel (cloudflared)
        ▼
┌──────────────────────────────────────────────────────────────────────┐
│  Oracle Cloud Always Free VM — Mumbai / Hyderabad (₹0 Forever)       │
│  4 Ampere ARM64 vCPUs · 24 GB RAM · 200 GB NVMe · 10 TB/mo Bandwidth │
│                                                                      │
│  ┌──────────────┐   /api/* & /ws/*   ┌───────────────────────────┐   │
│  │  web (Caddy) │ ─────────────────▶ │ vhyper-api (FastAPI 5050) │   │
│  │  React SPA   │                    │ DuckDB + V-Tensor + WS    │   │
│  └──────────────┘                    └─────┬──────────┬──────────┘   │
│                                            │          │              │
│                        ┌───────────────────┘          ▼              │
│                        ▼                        ┌───────────────┐    │
│             ┌────────────────────┐              │ legacy-api    │    │
│             │ Valkey L2 (512 MB) │              │ app.py (5051) │    │
│             │ NATS JetStream     │              └───────────────┘    │
│             └────────────────────┘                                   │
│                                                                      │
│  Linux systemd IST Timers (08:45 / 15:45 / 21:00 Asia/Kolkata)       │
│    └─▶ docker exec vprofitables-vhyper-5050 python update_all.py     │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Step 1 — Create Your Always-Free Oracle Cloud VM (Mumbai / Hyderabad)

1. Sign up at **[cloud.oracle.com](https://www.oracle.com/in/cloud/free/)** and choose **Home Region: `India West (Mumbai)`** or **`India South (Hyderabad)`**.
   - *Tip*: Staying strictly inside **4 ARM OCPUs + 24 GB RAM + 200 GB Boot Volume** is **Always Free (₹0)**. If Mumbai shows "Out of host capacity" on Free Tier, upgrading the account to **Pay-As-You-Go** while keeping resources within those exact Always-Free limits unlocks instant capacity and still bills **₹0**.
2. Go to **Compute → Instances → Create Instance**:
   - **Name**: `vprofitables-v2-hyper`
   - **Image**: `Canonical Ubuntu 24.04`
   - **Shape**: Click *Change Shape* → **Ampere** → `VM.Standard.A1.Flex` → **`4 OCPUs`**, **`24 GB RAM`**
   - **Boot Volume**: Set size to **`100 GB`** (plenty of room; up to 200 GB is free)
   - **SSH Keys**: Click **Save Private Key** (e.g., `C:\Users\HP\.ssh\oracle_vm.key`)
3. Click **Create** and note your VM's **Public IP Address**.
   - *Note*: You do **NOT** need to open port `80`, `443`, `5050`, or `8080` in Oracle Security Lists! Cloudflare Tunnel connects *outbound* from inside Docker.

---

## Step 2 — Bootstrap the VM & Install Linux IST Timers

SSH into your Oracle VM from Windows PowerShell:

```powershell
ssh -i "$env:USERPROFILE\.ssh\oracle_vm.key" ubuntu@<VM_PUBLIC_IP>
```

On the Ubuntu VM, clone your repo (or copy your project folder) to `/opt/vprofitables` and run the 1-click bootstrap script:

```bash
sudo mkdir -p /opt/vprofitables && sudo chown ubuntu:ubuntu /opt/vprofitables
cd /opt/vprofitables
# Clone your private GitHub repo (or upload via scp):
git clone <YOUR_REPO_URL> .

# Run the automated Ubuntu + Docker + Firewall + systemd IST timer installer:
chmod +x deploy/cloud/bootstrap_oracle_vm.sh
sudo ./deploy/cloud/bootstrap_oracle_vm.sh
```

This automatically configures:
- System timezone **`Asia/Kolkata` (IST)**
- **Docker Engine + Docker Compose**
- **UFW Firewall** (only SSH `22` open; zero public web ports exposed)
- **3 `systemd` IST Timers** (with `Persistent=true` catch-up):
  - `vprofitables-preopen.timer` — **08:45 IST Daily** (`--preopen`)
  - `vprofitables-postclose.timer` — **15:45 IST Daily** (`--postclose`)
  - `vprofitables-nightly.timer` — **21:00 IST Daily** (Full 5-Stage Institutional Rebuild)

---

## Step 3 — Upload Your Existing Market Database & Silver Parquet Lakehouse

From **Windows PowerShell** inside `d:\VPROFITABLES\vprofitables`, upload your pre-built SQLite database (`2.55 GB`) and Silver Parquet / Gold `V-Tensor` (`data_lake/`):

```powershell
.\deploy\cloud\sync_local_data_to_cloud.ps1 `
    -ServerHost "ubuntu@<VM_PUBLIC_IP>" `
    -SshKey "$env:USERPROFILE\.ssh\oracle_vm.key" `
    -IncludeSqlite
```

*(Future fallback syncs—if NSE ever rate-limits the cloud IP—can omit `-IncludeSqlite` to push just `data_lake/` in ~25 seconds!)*

---

## Step 4 — Connect Cloudflare Tunnel (Free HTTPS + Private Email-OTP Login)

1. Open **[Cloudflare Zero Trust Dashboard](https://one.dash.cloudflare.com/)** (Free plan, up to 50 users).
2. Go to **Networks → Tunnels → Create a tunnel → Cloudflared**:
   - Name it `vprofitables-v2-hyper`.
   - Copy the **Tunnel Token** (`eyJhIjoi...`).
3. On the **Public Hostname** tab inside that tunnel:
   - **Subdomain / Domain**: e.g. `vprofitables.yourdomain.com` *(or use a free domain/subdomain on Cloudflare DNS)*
   - **Service Type**: `HTTP`
   - **URL**: `web:8080`
4. **Lock it so ONLY YOU can open it** (highly recommended!):
   - Go to **Access → Applications → Add an Application → Self-hosted**
   - Enter your hostname `vprofitables.yourdomain.com`
   - Create an **Allow Policy** → Include → **Emails** → enter your personal email address.
   - Now opening Vprofitables on your phone sends a 1-time 6-digit login code to your email!

---

## Step 5 — Launch the 24×7 Stack

Back on your Oracle VM:

```bash
cd /opt/vprofitables
nano .env.cloud   # Paste your CLOUDFLARE_TUNNEL_TOKEN=... and save

docker compose -f docker-compose.cloud.yml --env-file .env.cloud --profile tunnel up -d --build
```

Verify all containers are healthy:

```bash
docker compose -f docker-compose.cloud.yml ps
curl -s http://127.0.0.1:8080/api/v2/platform/health
```

Now open **`https://vprofitables.yourdomain.com/#/my-dashboard`** on your phone or any browser!

---

## Useful Cloud Operations Commands

```bash
# Check live logs of FastAPI V-Hyper Gateway
docker logs -f vprofitables-vhyper-5050

# Manually trigger a fast V2.6 + Lakehouse + V-Tensor refresh anytime
docker exec vprofitables-vhyper-5050 python -X utf8 update_all.py --fast

# Inspect upcoming IST systemd timers & last run status
systemctl list-timers --all 'vprofitables-*'
journalctl -u vprofitables-nightly.service -n 50 --no-pager

# Update code & rebuild containers cleanly (zero data loss)
git pull && docker compose -f docker-compose.cloud.yml --env-file .env.cloud --profile tunnel up -d --build
```
