with open('app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Add trace_span around route dispatch in do_GET and do_POST
target_get = '''        try:
            result = self.route(ep, params)'''

replacement_get = '''        try:
            try:
                from core.telemetry import get_tracer
                _tracer = get_tracer()
                _span_cm = _tracer.start_as_current_span(f"http_get_{ep}", attributes={"http.route": f"/api/{ep}", "stock.symbol": str(hint)})
            except Exception:
                _span_cm = None

            if _span_cm:
                with _span_cm:
                    result = self.route(ep, params)
            else:
                result = self.route(ep, params)'''

if target_get in content:
    content = content.replace(target_get, replacement_get, 1)
    with open('app.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("SUCCESSFULLY_INSTRUMENTED_APP_ROUTES")
else:
    print("TARGET_NOT_FOUND")
