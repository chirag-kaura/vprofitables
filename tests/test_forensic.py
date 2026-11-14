import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.forensic_scanner import scan_forensic_risk

h1 = "XYZ Infra reports 10% revenue growth; statutory auditor resigned citing lack of information"
risk1, cb1, flags1 = scan_forensic_risk(h1)
print(f"Announcement: '{h1}'")
print(f"  -> Risk Score: {risk1} | Circuit Breaker: {cb1} | Flags: {flags1}\n")

h2 = "Reliance Retail announces 50 new store openings across Gujarat"
risk2, cb2, flags2 = scan_forensic_risk(h2)
print(f"Announcement: '{h2}'")
print(f"  -> Risk Score: {risk2} | Circuit Breaker: {cb2} | Flags: {flags2}")
