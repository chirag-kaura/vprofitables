PAGE_PATH = "pages/page_my_dashboard.py"
with open(PAGE_PATH, "r", encoding="utf-8") as f:
    content = f.read()

target = "${Number(x.checkpoints_passed||0)}/4 checks</p>"
replacement = "${Number(x.checkpoints_passed||0)}/4 checks${x.pillar_scores ? ` · <span style='color:var(--gold);font-weight:600;'>4-Pillars [P1:${x.pillar_scores.structure>0?'+1':x.pillar_scores.structure<0?'-1':'0'} P2:${x.pillar_scores.derivatives>0?'+1':x.pillar_scores.derivatives<0?'-1':'0'} P3:${x.pillar_scores.smart_money>0?'+1':x.pillar_scores.smart_money<0?'-1':'0'} P4:${x.pillar_scores.macro_sentiment>0?'+1':x.pillar_scores.macro_sentiment<0?'-1':'0'}]</span>` : ''}</p>"

if target in content:
    content = content.replace(target, replacement, 1)
    with open(PAGE_PATH, "w", encoding="utf-8") as f:
        f.write(content)
    print("Successfully enriched mdRenderOpportunities with 4-pillar badges")
else:
    print("Target not found in page_my_dashboard.py")
