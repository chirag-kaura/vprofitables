import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.absa_engine import extract_aspect_sentiments

headline = "US AI sell-off triggers slump for Infosys while TCS secures massive 500M mega deal"
entities = {
    "INFY": ["infosys", "infy"],
    "TCS": ["tcs", "tata consultancy"]
}

res = extract_aspect_sentiments(headline, entities)
print("Headline:", headline)
for sym, (score, clause) in res.items():
    print(f"  -> {sym}: Score={score:+.2f} | Clause: '{clause}'")
