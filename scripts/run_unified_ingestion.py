"""
Master Ingestion & Backfill Orchestrator
Automates multi-source historical backfills and ongoing live updates:
1. Participant-Wise OI (FII / DII / Client smart money flows from NSE Archives)
2. Historical PCR & Max Pain (F&O Bhavcopy archives)
3. Corporate Announcements & Material Events (NSE official feed)
4. Global Financial News & Sentiment (GDELT 2.0 Project)
"""

import sys
import subprocess
import datetime

def log(msg):
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{now}] {msg}")

def run_step(cmd, desc):
    log(f"Starting: {desc}...")
    res = subprocess.run(cmd, shell=True)
    if res.returncode == 0:
        log(f"SUCCESS: {desc}")
    else:
        log(f"WARNING: {desc} returned code {res.returncode}")

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'daily'
    
    log(f"=== Running Multi-Source Pipeline in [{mode.upper()}] Mode ===")
    
    # 1. Official Corporate Announcements (BSE/NSE)
    run_step("python scripts/ingest_nse_corporate.py", "NSE Corporate Announcements (Material Events)")
    
    # 2. Global GDELT Financial Sentiment
    run_step("python scripts/ingest_gdelt_news.py", "GDELT Global Market News & Sentiment")
    
    # 3. Participant OI
    if mode == 'backfill':
        # Backfill last 500 trading dates (~2 years)
        run_step("python scripts/ingest_participant_oi.py 500 2022-01-01", "Participant OI Backfill (FII/DII/Client)")
    else:
        # Daily topup (last 10 days)
        run_step("python scripts/ingest_participant_oi.py 10 2026-01-01", "Participant OI Daily Topup")
        
    # 4. Derivatives PCR & Max Pain Bhavcopy
    if mode == 'backfill':
        log("Running Historical F&O Bhavcopy (Year 2024)...")
        run_step("python -X utf8 download_bhavcopy.py --year 2024", "F&O Bhavcopy Backfill 2024")
    else:
        run_step("python -X utf8 download_bhavcopy.py --incremental", "F&O Bhavcopy Daily Incremental")
        
    log("=== Multi-Source Pipeline Run Finished ===")

if __name__ == '__main__':
    main()
