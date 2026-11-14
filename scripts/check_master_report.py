import sys
sys.stdout.reconfigure(encoding='utf-8')

c = open('app.py', 'r', encoding='utf-8').read()
idx = c.find('if ep == "master_report":')
idx_next = c.find('\n        if ep == ', idx + 30)
print(f"master_report spans from {idx} to {idx_next}")
print("End of master_report block:")
print(c[idx_next-600:idx_next])
