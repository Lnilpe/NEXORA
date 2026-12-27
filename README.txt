NEXORA 0.1 — прототип Windows
Установите Python 3.11+ и Ollama с официальных сайтов.
В PowerShell в папке проекта:
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull qwen2.5:3b
.venv\Scripts\python.exe main.py
Откройте http://127.0.0.1:8765 и введите код из консоли.
Для телефона в будущем используйте защищенный HTTPS-туннель с авторизацией, например Tailscale Serve. Пока сервер доступен только на самом ПК. Не открывайте порт в интернет.
