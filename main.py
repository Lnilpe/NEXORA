import os, secrets, hmac, platform, subprocess, threading
from flask import Flask, request, jsonify, render_template_string
import requests, psutil
app=Flask(__name__)
TOKEN=secrets.token_urlsafe(24)
PAGE='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NEXORA</title><style>body{background:#101323;color:#eef;font:16px system-ui;max-width:680px;margin:40px auto;padding:20px}h1{letter-spacing:8px;color:#a6a0ff}input,button,textarea{box-sizing:border-box;background:#20253c;color:white;border:1px solid #555b80;border-radius:12px;padding:14px;margin:5px 0}input,textarea{width:100%}button{cursor:pointer}pre{white-space:pre-wrap;background:#181c30;padding:20px;border-radius:16px}</style><h1>NEXORA</h1><p>Personal AI · 0.1</p><input id="token" type="password" placeholder="Код доступа из консоли"><textarea id="msg" placeholder="Напиши сообщение"></textarea><button onclick="go('chat')">Отправить</button><button onclick="go('status')">Состояние ПК</button><button onclick="if(confirm('Открыть калькулятор на ПК?'))go('calculator')">Калькулятор</button><pre id="out">Готова к подключению.</pre><script>async function go(action){let out=document.getElementById('out');out.textContent='Ожидание…';try{let r=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+document.getElementById('token').value},body:JSON.stringify({action,message:document.getElementById('msg').value})});let d=await r.json();out.textContent=d.reply||d.error}catch(e){out.textContent='Ошибка подключения'}}</script></html>'''
@app.get('/')
def index(): return render_template_string(PAGE)
@app.post('/api')
def api():
    if not hmac.compare_digest(request.headers.get('Authorization',''),'Bearer '+TOKEN): return jsonify(error='Неверный код доступа'),401
    d=request.get_json(silent=True) or {}; action=d.get('action')
    if action=='status': return jsonify(reply=f'ОС: {platform.system()}\nCPU: {psutil.cpu_percent()}%\nRAM: {psutil.virtual_memory().percent}%')
    if action=='calculator':
        if platform.system()!='Windows': return jsonify(error='Команда доступна только на Windows'),400
        subprocess.Popen(['calc.exe']); return jsonify(reply='Калькулятор запущен')
    if action=='chat':
        try:
            r=requests.post('http://127.0.0.1:11434/api/chat',json={'model':os.getenv('NEXORA_MODEL','qwen2.5:3b'),'messages':[{'role':'system','content':'Ты NEXORA, полезный ИИ-помощник. Отвечай на языке пользователя. Не утверждай, что выполнила действия на ПК.'},{'role':'user','content':str(d.get('message',''))[:8000]}],'stream':False},timeout=120);r.raise_for_status();return jsonify(reply=r.json()['message']['content'])
        except (requests.RequestException,KeyError,ValueError): return jsonify(error='Ollama недоступна или модель не установлена'),503
    return jsonify(error='Неизвестная команда'),400
if __name__=='__main__':
    print('NEXORA: http://127.0.0.1:8765\nКод доступа: '+TOKEN,flush=True)
    app.run(host='127.0.0.1',port=8765,debug=False)
