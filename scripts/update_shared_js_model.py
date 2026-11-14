with open('pages/_shared.js', 'r', encoding='utf-8') as f:
    content = f.read()

target = '''  window.onModelSelectChange = function(modelName) {
    window.__vprof_selected_model = modelName;
    try {
      localStorage.setItem('vprof_chat_model', modelName);
    } catch(e) {}
    const label = document.getElementById('vprof-chat-model-label');
    if (label) {
      if (modelName.includes('7b')) label.textContent = 'Qwen 2.5 7B (Edge)';
      else if (modelName.includes('gemma')) label.textContent = 'Gemma Latest (Edge)';
      else if (modelName.includes('13b') || modelName.includes('finance')) label.textContent = 'Finance 13B (Edge)';
      else label.textContent = modelName;
    }
  };

  function syncChatModelDropdown() {
    try {
      const saved = localStorage.getItem('vprof_chat_model') || 'qwen2.5:7b';
      window.__vprof_selected_model = saved;
      const sel = document.getElementById('vprof-chat-model-select');
      if (sel) sel.value = saved;
      const label = document.getElementById('vprof-chat-model-label');
      if (label) {
        if (saved.includes('7b')) label.textContent = 'Qwen 2.5 7B (Edge)';
        else if (saved.includes('gemma')) label.textContent = 'Gemma Latest (Edge)';
        else if (saved.includes('13b') || saved.includes('finance')) label.textContent = 'Finance 13B (Edge)';
      }
    } catch(e) {}
  }'''

replacement = '''  window.onModelSelectChange = function(modelName) {
    window.__vprof_selected_model = modelName;
    try {
      localStorage.setItem('vprof_chat_model', modelName);
    } catch(e) {}
    const label = document.getElementById('vprof-chat-model-label');
    if (label) {
      if (modelName.includes('120b') || modelName.includes('groq') || modelName.includes('openai')) {
        label.textContent = 'Groq 120B (LangGraph + RAGAS)';
      } else if (modelName.includes('7b')) {
        label.textContent = 'Qwen 2.5 7B (Edge)';
      } else if (modelName.includes('gemma')) {
        label.textContent = 'Gemma Latest (Edge)';
      } else if (modelName.includes('13b') || modelName.includes('finance')) {
        label.textContent = 'Finance 13B (Edge)';
      } else {
        label.textContent = modelName;
      }
    }
  };

  function syncChatModelDropdown() {
    try {
      const saved = localStorage.getItem('vprof_chat_model') || 'openai/gpt-oss-120b';
      window.__vprof_selected_model = saved;
      const sel = document.getElementById('vprof-chat-model-select');
      if (sel) sel.value = saved;
      const label = document.getElementById('vprof-chat-model-label');
      if (label) {
        if (saved.includes('120b') || saved.includes('groq') || saved.includes('openai')) {
          label.textContent = 'Groq 120B (LangGraph + RAGAS)';
        } else if (saved.includes('7b')) {
          label.textContent = 'Qwen 2.5 7B (Edge)';
        } else if (saved.includes('gemma')) {
          label.textContent = 'Gemma Latest (Edge)';
        } else if (saved.includes('13b') || saved.includes('finance')) {
          label.textContent = 'Finance 13B (Edge)';
        } else {
          label.textContent = saved;
        }
      }
    } catch(e) {}
  }'''

if target in content:
    content = content.replace(target, replacement, 1)
    with open('pages/_shared.js', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Updated pages/_shared.js model sync successfully!")
else:
    print("Target not found in pages/_shared.js")
