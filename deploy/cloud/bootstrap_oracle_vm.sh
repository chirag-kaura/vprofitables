#!/usr/bin/env bash
# ============================================================================
# VPROFITABLES V2-HYPER — Oracle Cloud Always Free (Ubuntu 24.04 ARM64) Setup
# ============================================================================
# Run once on your fresh Oracle Cloud Mumbai / Hyderabad VM:
#   chmod +x deploy/cloud/bootstrap_oracle_vm.sh
#   sudo ./deploy/cloud/bootstrap_oracle_vm.sh
# ============================================================================
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
echo "============================================================================"
echo "  VPROFITABLES V2-HYPER — Oracle Cloud Always Free Bootstrap"
echo "  App Directory: ${APP_DIR}"
echo "============================================================================"

echo "[1/6] Setting system timezone to Asia/Kolkata (IST)..."
timedatectl set-timezone Asia/Kolkata

echo "[2/6] Installing Docker Engine, Docker Compose plugin, git & rsync..."
apt-get update -y
apt-get install -y ca-certificates curl gnupg git rsync ufw
if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker
if [ -n "${SUDO_USER:-}" ]; then
    usermod -aG docker "${SUDO_USER}" || true
fi

echo "[3/6] Hardening host firewall (SSH only; Cloudflare Tunnel requires ZERO open web ports)..."
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw --force enable

echo "[4/6] Ensuring 4 GB safety swapfile (in addition to 24 GB Always-Free RAM)..."
if [ ! -f /swapfile ]; then
    fallocate -l 4G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "[5/6] Installing Linux systemd IST Timers (08:45 / 15:45 / 21:00 IST)..."
cp "${APP_DIR}"/deploy/cloud/systemd/vprofitables-*.service /etc/systemd/system/
cp "${APP_DIR}"/deploy/cloud/systemd/vprofitables-*.timer   /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now vprofitables-preopen.timer
systemctl enable --now vprofitables-postclose.timer
systemctl enable --now vprofitables-nightly.timer

echo "[6/6] Ensuring data directories & .env.cloud template exist..."
mkdir -p "${APP_DIR}/data_lake" "${APP_DIR}/logs"
if [ ! -f "${APP_DIR}/.env.cloud" ]; then
    cp "${APP_DIR}/deploy/cloud/.env.cloud.example" "${APP_DIR}/.env.cloud"
    echo "  [ACTION NEEDED] Edit ${APP_DIR}/.env.cloud and paste your CLOUDFLARE_TUNNEL_TOKEN!"
fi

echo ""
echo "============================================================================"
echo "  BOOTSTRAP COMPLETE! Active IST Timers:"
echo "============================================================================"
systemctl list-timers --all 'vprofitables-*' --no-pager
echo ""
echo "Next Steps:"
echo "  1. Sync your local market_data_v2.db and data_lake/ from Windows using:"
echo "     .\\deploy\\cloud\\sync_local_data_to_cloud.ps1 -ServerHost ubuntu@<VM_PUBLIC_IP> -SshKey C:\\path\\to\\oracle.key"
echo "  2. Paste your Cloudflare Tunnel token into: ${APP_DIR}/.env.cloud"
echo "  3. Launch the 24x7 stack:"
echo "     cd ${APP_DIR} && docker compose -f docker-compose.cloud.yml --env-file .env.cloud --profile tunnel up -d --build"
echo "============================================================================"
