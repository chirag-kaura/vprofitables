with open('pages/page_admin.py', 'r', encoding='utf-8') as f:
    content = f.read()

target = '''  <!-- System Health & Telemetry Grid -->'''

observability_block = '''  <!-- Distributed Observability & Telemetry Dashboards -->
  <div style="margin-bottom:28px;">
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
      <div style="font-family:'Orbitron',sans-serif; font-size:0.95rem; color:var(--white); font-weight:700; letter-spacing:0.5px; display:flex; align-items:center; gap:8px;">
        <span>📡 DISTRIBUTED OBSERVABILITY & EVENT STREAMING CONSOLES</span>
        <span style="font-size:0.65rem; color:var(--green); background:rgba(0,230,118,0.1); border:1px solid rgba(0,230,118,0.4); padding:1px 6px; border-radius:3px; font-family:'JetBrains Mono',monospace;">LIVE DOCKER STACK</span>
      </div>
      <span style="font-size:0.7rem; color:var(--dim); font-family:'JetBrains Mono',monospace;">CLICK TO LAUNCH WEB UI IN NEW TAB</span>
    </div>
    
    <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(280px, 1fr)); gap:14px;">
      
      <!-- Jaeger UI Card -->
      <a href="http://localhost:16686" target="_blank" class="card" style="padding:16px; text-decoration:none; display:flex; align-items:center; gap:16px; border:1px solid rgba(0,212,255,0.3); transition:all 0.2s ease; background:linear-gradient(135deg, rgba(0,212,255,0.05), rgba(10,25,35,0.8));">
        <div style="font-size:2.2rem; flex-shrink:0;">🔍</div>
        <div style="flex:1;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
            <span style="font-family:'Orbitron',sans-serif; font-size:0.92rem; font-weight:700; color:var(--cyan);">JAEGER TRACING</span>
            <span style="font-size:0.65rem; color:var(--cyan); font-family:'JetBrains Mono',monospace; background:rgba(0,212,255,0.15); padding:1px 6px; border-radius:3px;">:16686 ↗</span>
          </div>
          <p style="font-size:0.73rem; color:var(--dim); margin:0; line-height:1.4;">Microsecond span waterfalls, SQLite query execution trees, and Copilot tool latency inspection.</p>
        </div>
      </a>

      <!-- Redpanda Console Card -->
      <a href="http://localhost:8085" target="_blank" class="card" style="padding:16px; text-decoration:none; display:flex; align-items:center; gap:16px; border:1px solid rgba(255,82,82,0.3); transition:all 0.2s ease; background:linear-gradient(135deg, rgba(255,82,82,0.05), rgba(10,25,35,0.8));">
        <div style="font-size:2.2rem; flex-shrink:0;">🐼</div>
        <div style="flex:1;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
            <span style="font-family:'Orbitron',sans-serif; font-size:0.92rem; font-weight:700; color:#FF5252;">REDPANDA CONSOLE</span>
            <span style="font-size:0.65rem; color:#FF5252; font-family:'JetBrains Mono',monospace; background:rgba(255,82,82,0.15); padding:1px 6px; border-radius:3px;">:8085 ↗</span>
          </div>
          <p style="font-size:0.73rem; color:var(--dim); margin:0; line-height:1.4;">Kafka topics, live market tick streams (`market.ticks`), trade signals, and consumer lag audits.</p>
        </div>
      </a>

      <!-- Grafana Card -->
      <a href="http://localhost:3000" target="_blank" class="card" style="padding:16px; text-decoration:none; display:flex; align-items:center; gap:16px; border:1px solid rgba(255,160,0,0.3); transition:all 0.2s ease; background:linear-gradient(135deg, rgba(255,160,0,0.05), rgba(10,25,35,0.8));">
        <div style="font-size:2.2rem; flex-shrink:0;">📊</div>
        <div style="flex:1;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
            <span style="font-family:'Orbitron',sans-serif; font-size:0.92rem; font-weight:700; color:var(--gold);">GRAFANA SUITE</span>
            <span style="font-size:0.65rem; color:var(--gold); font-family:'JetBrains Mono',monospace; background:rgba(255,160,0,0.15); padding:1px 6px; border-radius:3px;">:3000 ↗</span>
          </div>
          <p style="font-size:0.73rem; color:var(--dim); margin:0; line-height:1.4;">Unified real-time dashboards correlating Prometheus timeseries metrics with Jaeger trace spans.</p>
        </div>
      </a>

      <!-- Prometheus Card -->
      <a href="http://localhost:9090" target="_blank" class="card" style="padding:16px; text-decoration:none; display:flex; align-items:center; gap:16px; border:1px solid rgba(230,81,0,0.3); transition:all 0.2s ease; background:linear-gradient(135deg, rgba(230,81,0,0.05), rgba(10,25,35,0.8));">
        <div style="font-size:2.2rem; flex-shrink:0;">🔥</div>
        <div style="flex:1;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
            <span style="font-family:'Orbitron',sans-serif; font-size:0.92rem; font-weight:700; color:#FF7043;">PROMETHEUS ENGINE</span>
            <span style="font-size:0.65rem; color:#FF7043; font-family:'JetBrains Mono',monospace; background:rgba(230,81,0,0.15); padding:1px 6px; border-radius:3px;">:9090 ↗</span>
          </div>
          <p style="font-size:0.73rem; color:var(--dim); margin:0; line-height:1.4;">Raw metric query explorer, scrape targets, and Pandera data validation rejection counters.</p>
        </div>
      </a>

    </div>
  </div>

  <!-- System Health & Telemetry Grid -->'''

if target in content:
    content = content.replace(target, observability_block, 1)
    with open('pages/page_admin.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("SUCCESSFULLY_INJECTED_OBSERVABILITY_CONSOLE_LINKS")
else:
    print("TARGET_NOT_FOUND")
