with open('pages/_shared.js', 'r', encoding='utf-8') as f:
    content = f.read()

target = '''        const replyHtml = parseMarkdown(res.reply);
        const botDiv = document.createElement("div");
        botDiv.className = "vprof-chat-msg msg-assistant";
        botDiv.innerHTML = `
          <div class="vprof-msg-avatar"><img src="/static/v_logo.jpg" alt="V" class="vprof-avatar-img"></div>
          <div class="vprof-msg-bubble">${replyHtml}</div>
        `;
        container.appendChild(botDiv);'''

replacement = '''        const replyHtml = parseMarkdown(res.reply);
        const botDiv = document.createElement("div");
        botDiv.className = "vprof-chat-msg msg-assistant";

        let extraHtml = "";

        // 1. Render Interactive Plotly Candlestick Chart
        if (res.chart_fig && res.chart_fig.data) {
          const chartId = "vprof-chart-" + Date.now();
          extraHtml += `
            <div style="margin-top:12px; border:1px solid #1e293b; border-radius:8px; overflow:hidden;">
              <div id="${chartId}" style="width:100%; height:380px;"></div>
            </div>
          `;
          setTimeout(() => {
            if (window.Plotly && document.getElementById(chartId)) {
              window.Plotly.newPlot(chartId, res.chart_fig.data, res.chart_fig.layout, {responsive: true, displayModeBar: false});
            }
          }, 100);
        }

        // 2. Expandable Agentic Scorecard & Granular Iteration Inspector
        if (res.overall_score !== undefined || (res.iteration_traces && res.iteration_traces.length > 0)) {
          const score = res.overall_score !== undefined ? res.overall_score : 1.0;
          const scorePct = Math.round(score * 100);
          const verdictColor = res.verdict === "PASS" ? "#10b981" : "#f59e0b";
          const tracesJson = (JSON.stringify(res.iteration_traces || [], null, 2) || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

          extraHtml += `
            <details style="margin-top:10px; border:1px solid #334155; border-radius:6px; background:#0f172a; padding:8px 12px; font-size:12px;">
              <summary style="cursor:pointer; color:#94a3b8; font-weight:600; display:flex; align-items:center; justify-content:space-between;">
                <span>📋 Agentic Scorecard & Granular Iteration Inspector</span>
                <span style="background:${verdictColor}22; color:${verdictColor}; padding:2px 8px; border-radius:4px; border:1px solid ${verdictColor}55;">
                  ${res.verdict || "PASS"} (${scorePct}%)
                </span>
              </summary>
              <div style="margin-top:10px; border-top:1px solid #1e293b; padding-top:8px;">
                <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:8px; margin-bottom:10px;">
                  <div style="background:#1e293b; padding:6px 10px; border-radius:4px;">
                    <div style="color:#64748b; font-size:10px;">Overall Score</div>
                    <div style="color:#38bdf8; font-weight:700; font-size:14px;">${res.overall_score !== undefined ? res.overall_score : 'N/A'}</div>
                  </div>
                  <div style="background:#1e293b; padding:6px 10px; border-radius:4px;">
                    <div style="color:#64748b; font-size:10px;">Simplicity (0.3x)</div>
                    <div style="color:#a78bfa; font-weight:700; font-size:14px;">${res.simplicity_score !== undefined ? res.simplicity_score : 'N/A'}</div>
                  </div>
                  <div style="background:#1e293b; padding:6px 10px; border-radius:4px;">
                    <div style="color:#64748b; font-size:10px;">Feature Content (0.7x)</div>
                    <div style="color:#34d399; font-weight:700; font-size:14px;">${res.feature_score !== undefined ? res.feature_score : 'N/A'}</div>
                  </div>
                </div>
                <div style="color:#64748b; font-size:11px; margin-bottom:4px;">Execution Minute-by-Minute Traces & Tool Payloads:</div>
                <pre style="background:#020617; color:#cbd5e1; padding:8px; border-radius:4px; max-height:180px; overflow-y:auto; font-size:11px; font-family:monospace; margin:0;">${tracesJson}</pre>
              </div>
            </details>
          `;
        }

        botDiv.innerHTML = `
          <div class="vprof-msg-avatar"><img src="/static/v_logo.jpg" alt="V" class="vprof-avatar-img"></div>
          <div class="vprof-msg-bubble">
            ${replyHtml}
            ${extraHtml}
          </div>
        `;
        container.appendChild(botDiv);'''

if target in content:
    content = content.replace(target, replacement, 1)
    with open('pages/_shared.js', 'w', encoding='utf-8') as f:
        f.write(content)
    print('Updated pages/_shared.js successfully!')
else:
    print('Target not found in pages/_shared.js')
