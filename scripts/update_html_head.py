with open('pages/_html_head.html', 'r', encoding='utf-8') as f:
    content = f.read()

target = '''        <!-- 3-Model Dropdown Switcher (7B / Gemma Latest / Finance 13B) -->
        <select id="vprof-chat-model-select" class="vprof-chat-model-dropdown" onchange="onModelSelectChange(this.value)" title="Switch AI Edge Model">
          <option value="qwen2.5:7b">⚡ Qwen 2.5 7B</option>
          <option value="gemma4:latest">💎 Gemma Latest</option>
          <option value="finance-13b">🏦 Finance 13B</option>
        </select>'''

replacement = '''        <!-- Multi-Model Dropdown Switcher including Groq 120B Flagship -->
        <select id="vprof-chat-model-select" class="vprof-chat-model-dropdown" onchange="onModelSelectChange(this.value)" title="Switch AI Model">
          <option value="openai/gpt-oss-120b" selected>🚀 Groq 120B (LangGraph + RAGAS)</option>
          <option value="qwen2.5:7b">⚡ Qwen 2.5 7B</option>
          <option value="gemma4:latest">💎 Gemma Latest</option>
          <option value="finance-13b">🏦 Finance 13B</option>
        </select>'''

if target in content:
    content = content.replace(target, replacement, 1)
    with open('pages/_html_head.html', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Updated pages/_html_head.html successfully!")
else:
    print("Target not found in pages/_html_head.html")
