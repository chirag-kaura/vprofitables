import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.expectation_engine import calculate_surprise_adjusted_sentiment

h1 = "HDFC Bank Q2 net profit jumps 15% to Rs 16,820 crore but misses street estimates"
score, surp = calculate_surprise_adjusted_sentiment("HDFCBANK", 0.65, h1)
print(f"Headline: '{h1}'")
print(f"  -> Raw Score: +0.65 | Adjusted Score: {score:+.2f} | Surprise: {surp}%\n")

h2 = "Tata Motors beats quarterly profit estimates on robust JLR margin recovery"
score2, surp2 = calculate_surprise_adjusted_sentiment("TATAMOTORS", 0.35, h2)
print(f"Headline: '{h2}'")
print(f"  -> Raw Score: +0.35 | Adjusted Score: {score2:+.2f} | Surprise: {surp2}%")
