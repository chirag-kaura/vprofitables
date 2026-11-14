import urllib.request
import json

def inspect_jaeger():
    try:
        url = 'http://localhost:16686/api/traces?service=vprofitables-engine&limit=10'
        with urllib.request.urlopen(url) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            traces = data.get('data', [])
            print(f'Total traces in Jaeger for vprofitables-engine: {len(traces)}')
            for t in traces[:5]:
                spans = t.get('spans', [])
                root = spans[0] if spans else {}
                dur_ms = root.get('duration', 0) / 1000.0
                print(f"Trace: {t.get('traceID')} | Op: {root.get('operationName')} | Latency: {dur_ms:.2f}ms | Spans: {len(spans)}")
    except Exception as e:
        print('Error:', e)

if __name__ == '__main__':
    inspect_jaeger()
