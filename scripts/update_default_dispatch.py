with open('pages/_shared.js', 'r', encoding='utf-8') as f:
    c = f.read()

target = 'model: window.__vprof_selected_model || localStorage.getItem("vprof_chat_model") || "qwen2.5:7b"'
replacement = 'model: window.__vprof_selected_model || localStorage.getItem("vprof_chat_model") || "openai/gpt-oss-120b"'

if target in c:
    c = c.replace(target, replacement, 1)
    with open('pages/_shared.js', 'w', encoding='utf-8') as f:
        f.write(c)
    print("Default model in dispatch updated to Groq 120B successfully!")
else:
    print("Target not found")
