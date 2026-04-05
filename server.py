"""
Веб-сервер для Jarvis Ludomans V1.
- Главная страница для скачивания
- Админ панель (ключ: energobar) — управление подписками
- API для активации лицензий
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timedelta
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import logging

logger = logging.getLogger("jarvis")

# Путь к файлу базы подписок
SUBSCRIPTIONS_FILE = Path(__file__).parent / "subscriptions.json"
ADMIN_KEY = "energobar"

# Google Drive ссылка для скачивания (заменить на реальную)
DOWNLOAD_URL = "https://drive.google.com/your-jarvis-download-link"


class SubscriptionDB:
    """База подписок."""

    def __init__(self):
        self._subscriptions: dict[str, dict] = {}  # license_key -> data
        self._load()

    def _load(self):
        if SUBSCRIPTIONS_FILE.exists():
            try:
                with open(SUBSCRIPTIONS_FILE, "r", encoding="utf-8") as f:
                    self._subscriptions = json.load(f)
            except Exception:
                self._subscriptions = {}

    def _save(self):
        with open(SUBSCRIPTIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(self._subscriptions, f, indent=2, ensure_ascii=False)

    def create_key(self, hwid: str, days: int) -> dict:
        """Создаёт ключ подписки."""
        import secrets
        key = f"JARVIS-{days}D-{secrets.token_hex(8).upper()}"
        now = datetime.now().isoformat()
        expires = (datetime.now() + timedelta(days=days)).isoformat()

        self._subscriptions[key] = {
            "hwid": hwid,
            "subscription_type": f"{days}d",
            "issued_at": now,
            "expires_at": expires,
            "days": days,
            "is_active": True,
            "hwid_bound": bool(hwid),
        }
        self._save()
        return {"key": key, "expires_at": expires, "days": days}

    def validate_key(self, key: str, hwid: str) -> dict:
        """Валидирует ключ и возвращает результат."""
        sub = self._subscriptions.get(key)
        if not sub:
            return {"valid": False, "error": "Ключ не найден"}

        if not sub.get("is_active", False):
            return {"valid": False, "error": "Ключ деактивирован"}

        # Проверяем HWID если привязан
        if sub.get("hwid_bound") and sub.get("hwid") != hwid:
            return {"valid": False, "error": "Ключ привязан к другому ПК"}

        # Проверяем срок
        try:
            expiry = datetime.fromisoformat(sub["expires_at"])
            if datetime.now() > expiry:
                return {"valid": False, "error": "Подписка истекла"}
            days_left = (expiry - datetime.now()).days
            return {
                "valid": True,
                "expires_at": sub["expires_at"],
                "days_remaining": days_left,
                "subscription_type": sub["subscription_type"],
            }
        except Exception:
            return {"valid": False, "error": "Ошибка проверки срока"}

    def deactivate_key(self, key: str) -> dict:
        """Деактивирует ключ."""
        if key in self._subscriptions:
            self._subscriptions[key]["is_active"] = False
            self._save()
            return {"success": True, "message": f"Ключ {key} деактивирован"}
        return {"success": False, "error": "Ключ не найден"}

    def list_subscriptions(self) -> list[dict]:
        """Возвращает все подписки."""
        result = []
        for key, data in self._subscriptions.items():
            result.append({"key": key, **data})
        return result


class JarvisWebHandler(SimpleHTTPRequestHandler):
    """Обработчик HTTP запросов."""

    db = SubscriptionDB()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        if path == "" or path == "/":
            self._serve_homepage()
        elif path == "/admin":
            self._serve_admin()
        elif path == "/api/list":
            self._api_list_keys()
        elif path.startswith("/api/download"):
            self._api_download_link()
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        if path == "/api/validate":
            self._api_validate_key()
        elif path == "/api/create":
            self._api_create_key()
        elif path == "/api/deactivate":
            self._api_deactivate_key()
        elif path == "/admin/login":
            self._admin_login()
        else:
            self._send_json({"error": "Not found"}, 404)

    # ─── HTML Pages ──────────────────────────────

    def _serve_homepage(self):
        html = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Jarvis Ludomans V1 — Скачать</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
  font-family: 'Segoe UI', system-ui, sans-serif;
  background: #0a0e17;
  color: #e2e8f0;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
}
header {
  width: 100%;
  padding: 20px 40px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid #1a2740;
}
header h1 { font-size: 22px; color: #2dd4bf; }
header a { color: #94a3b8; text-decoration: none; font-size: 14px; }
header a:hover { color: #2dd4bf; }
.hero {
  max-width: 700px;
  text-align: center;
  padding: 80px 20px;
}
.hero h2 {
  font-size: 48px;
  font-weight: 700;
  background: linear-gradient(135deg, #2dd4bf, #3b82f6);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  margin-bottom: 16px;
}
.hero p {
  font-size: 18px;
  color: #94a3b8;
  margin-bottom: 40px;
  line-height: 1.6;
}
.btn {
  display: inline-block;
  padding: 16px 40px;
  border-radius: 12px;
  font-size: 18px;
  font-weight: 600;
  text-decoration: none;
  transition: all 0.2s;
  cursor: pointer;
  border: none;
}
.btn-primary {
  background: linear-gradient(135deg, #2dd4bf, #06b6d4);
  color: #0a0e17;
}
.btn-primary:hover { transform: translateY(-2px); box-shadow: 0 8px 30px rgba(45,212,191,0.3); }
.btn-secondary {
  background: #111a2b;
  color: #94a3b8;
  border: 1px solid #1a2740;
  margin-top: 12px;
}
.features {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 20px;
  max-width: 800px;
  padding: 0 20px 60px;
}
.feature {
  background: #0d1320;
  border: 1px solid #1a2740;
  border-radius: 12px;
  padding: 24px;
  text-align: center;
}
.feature h3 { color: #2dd4bf; margin-bottom: 8px; }
.feature p { color: #64748b; font-size: 14px; }
.plans {
  max-width: 800px;
  padding: 0 20px 60px;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 20px;
}
.plan {
  background: #0d1320;
  border: 1px solid #1a2740;
  border-radius: 12px;
  padding: 28px;
  text-align: center;
}
.plan h3 { font-size: 20px; margin-bottom: 8px; }
.plan .price { font-size: 32px; font-weight: 700; color: #2dd4bf; margin: 12px 0; }
.plan .price span { font-size: 14px; color: #64748b; }
.plan ul { list-style: none; padding: 0; margin: 16px 0; }
.plan ul li { color: #94a3b8; font-size: 14px; padding: 4px 0; }
.plan ul li::before { content: "✓ "; color: #10b981; }
footer {
  padding: 20px;
  color: #475569;
  font-size: 13px;
  text-align: center;
  border-top: 1px solid #1a2740;
  width: 100%;
}
</style>
</head>
<body>
<header>
  <h1>◉ Jarvis Ludomans</h1>
  <a href="/admin">Админ</a>
</header>
<div class="hero">
  <h2>Jarvis Ludomans V1</h2>
  <p>
    Голосовой ассистент нового поколения. Управление Windows голосом, 
    офлайн распознавание, AI через OpenRouter. Скажи "Джарвис" — и он слушает.
  </p>
  <a href='""" + DOWNLOAD_URL + """' class="btn btn-primary" target="_blank">⬇ Скачать Jarvis</a>
  <br>
  <button class="btn btn-secondary" onclick="document.getElementById('activate').style.display='block'">
    🔑 Активировать лицензию
  </button>
  <div id="activate" style="display:none; margin-top:24px; background:#0d1320; padding:20px; border-radius:12px; border:1px solid #1a2740;">
    <input id="keyInput" type="text" placeholder="Вставьте ключ лицензии..." 
           style="width:100%%; padding:12px; background:#0a0e17; border:1px solid #1a2740; border-radius:8px; color:#e2e8f0; font-size:14px;">
    <br><br>
    <button class="btn btn-primary" onclick="activateKey()" style="font-size:14px; padding:10px 24px;">Активировать</button>
    <p id="keyResult" style="margin-top:12px; font-size:14px;"></p>
  </div>
</div>
<div class="features">
  <div class="feature">
    <h3>🎤 Голосовое управление</h3>
    <p>Скажите "Джарвис" и дайте команду. Работает из любого приложения.</p>
  </div>
  <div class="feature">
    <h3>🧠 AI через OpenRouter</h3>
    <p>Понимает любые команды. Открывает сайты, приложения, ищет в интернете.</p>
  </div>
  <div class="feature">
    <h3>🔒 Лицензия по HWID</h3>
    <p>Привязка к железу. Подписки на 1, 7 или 30 дней.</p>
  </div>
</div>
<h2 style="max-width:800px; padding:0 20px; margin-bottom:20px;">Тарифы</h2>
<div class="plans">
  <div class="plan">
    <h3>1 день</h3>
    <div class="price">Тест</div>
    <ul>
      <li>Полный функционал</li>
      <li>Привязка к HWID</li>
      <li>1 устройство</li>
    </ul>
  </div>
  <div class="plan">
    <h3>7 дней</h3>
    <div class="price">Неделя</div>
    <ul>
      <li>Полный функционал</li>
      <li>Привязка к HWID</li>
      <li>1 устройство</li>
    </ul>
  </div>
  <div class="plan">
    <h3>30 дней</h3>
    <div class="price">Месяц</div>
    <ul>
      <li>Полный функционал</li>
      <li>Привязка к HWID</li>
      <li>Приоритетная поддержка</li>
    </ul>
  </div>
</div>
<footer>
  Jarvis Ludomans V1 &copy; 2025. Все права защищены.
</footer>
<script>
async function activateKey() {
  const key = document.getElementById('keyInput').value;
  const hwid = 'unknown'; // Клиент не знает HWID сервера
  const res = await fetch('/api/validate', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({key, hwid})
  });
  const data = await res.json();
  const el = document.getElementById('keyResult');
  if (data.valid) {
    el.style.color = '#10b981';
    el.textContent = '✅ Подписка активна! Осталось ' + data.days_remaining + ' дней.';
  } else {
    el.style.color = '#ef4444';
    el.textContent = '❌ ' + (data.error || 'Ошибка активации');
  }
}
</script>
</body>
</html>"""
        self._send_html(html)

    def _serve_admin(self):
        html = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Admin — Jarvis Ludomans</title>
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body {
  font-family: 'Segoe UI', system-ui, sans-serif;
  background: #0a0e17;
  color: #e2e8f0;
  min-height: 100vh;
}
.login-form {
  max-width: 400px;
  margin: 120px auto;
  text-align: center;
}
.login-form h2 { margin-bottom: 20px; color: #f59e0b; }
.login-form input {
  width: 100%;
  padding: 14px;
  background: #0d1320;
  border: 1px solid #1a2740;
  border-radius: 8px;
  color: #e2e8f0;
  font-size: 16px;
  margin-bottom: 12px;
}
.login-form button {
  padding: 14px 32px;
  background: #f59e0b;
  color: #0a0e17;
  border: none;
  border-radius: 8px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
}
.dashboard { display: none; padding: 30px; }
.dashboard h2 { color: #f59e0b; margin-bottom: 20px; }
.section {
  background: #0d1320;
  border: 1px solid #1a2740;
  border-radius: 12px;
  padding: 24px;
  margin-bottom: 20px;
}
.section h3 { color: #2dd4bf; margin-bottom: 12px; }
.form-row { display: flex; gap: 10px; margin-bottom: 12px; }
.form-row input, .form-row select {
  flex: 1;
  padding: 10px;
  background: #0a0e17;
  border: 1px solid #1a2740;
  border-radius: 6px;
  color: #e2e8f0;
  font-size: 14px;
}
.btn {
  padding: 10px 20px;
  border: none;
  border-radius: 6px;
  font-weight: 600;
  cursor: pointer;
  font-size: 14px;
}
.btn-create { background: #10b981; color: #0a0e17; }
.btn-deactivate { background: #ef4444; color: white; }
.btn-list { background: #3b82f6; color: white; }
.result {
  margin-top: 12px;
  padding: 12px;
  border-radius: 6px;
  font-size: 14px;
  display: none;
}
.result.success { background: #064e3b; color: #6ee7b7; display: block; }
.result.error { background: #7f1d1d; color: #fca5a5; display: block; }
table { width: 100%; border-collapse: collapse; margin-top: 12px; }
th, td { padding: 10px; text-align: left; border-bottom: 1px solid #1a2740; font-size: 13px; }
th { color: #2dd4bf; }
</style>
</head>
<body>
<div class="login-form" id="loginForm">
  <h2>🔐 Admin Panel</h2>
  <input type="password" id="adminKey" placeholder="Ключ доступа...">
  <br>
  <button onclick="login()">Войти</button>
  <p id="loginError" style="color:#ef4444; margin-top:12px; display:none;"></p>
</div>
<div class="dashboard" id="dashboard">
  <h2>⚙ Jarvis Ludomans — Admin Panel</h2>
  
  <div class="section">
    <h3>🔑 Создать ключ</h3>
    <div class="form-row">
      <input id="hwidInput" placeholder="HWID (необязательно)">
      <select id="daysSelect">
        <option value="1">1 день</option>
        <option value="7">7 дней</option>
        <option value="30">30 дней</option>
      </select>
      <button class="btn btn-create" onclick="createKey()">Создать</button>
    </div>
    <div id="createResult" class="result"></div>
  </div>

  <div class="section">
    <h3>❌ Деактивировать ключ</h3>
    <div class="form-row">
      <input id="deactKey" placeholder="Ключ лицензии...">
      <button class="btn btn-deactivate" onclick="deactivateKey()">Деактивировать</button>
    </div>
    <div id="deactResult" class="result"></div>
  </div>

  <div class="section">
    <h3>📋 Все подписки</h3>
    <button class="btn btn-list" onclick="listKeys()">Загрузить</button>
    <div id="listResult" style="margin-top:12px;"></div>
  </div>
</div>
<script>
let adminToken = '';

async function login() {
  const key = document.getElementById('adminKey').value;
  const res = await fetch('/admin/login', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({key})
  });
  const data = await res.json();
  if (data.success) {
    adminToken = data.token;
    document.getElementById('loginForm').style.display = 'none';
    document.getElementById('dashboard').style.display = 'block';
  } else {
    const el = document.getElementById('loginError');
    el.textContent = data.error;
    el.style.display = 'block';
  }
}

async function createKey() {
  const hwid = document.getElementById('hwidInput').value;
  const days = document.getElementById('daysSelect').value;
  const res = await fetch('/api/create', {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'Authorization': adminToken},
    body: JSON.stringify({hwid, days: parseInt(days)})
  });
  const data = await res.json();
  const el = document.getElementById('createResult');
  if (data.key) {
    el.className = 'result success';
    el.textContent = 'Ключ: ' + data.key + ' | ' + data.days + ' дней | До: ' + data.expires_at;
  } else {
    el.className = 'result error';
    el.textContent = 'Ошибка: ' + (data.error || 'Неизвестная');
  }
}

async function deactivateKey() {
  const key = document.getElementById('deactKey').value;
  const res = await fetch('/api/deactivate', {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'Authorization': adminToken},
    body: JSON.stringify({key})
  });
  const data = await res.json();
  const el = document.getElementById('deactResult');
  if (data.success) {
    el.className = 'result success';
    el.textContent = data.message;
  } else {
    el.className = 'result error';
    el.textContent = data.error;
  }
}

async function listKeys() {
  const res = await fetch('/api/list', {headers: {'Authorization': adminToken}});
  const data = await res.json();
  const el = document.getElementById('listResult');
  if (data.subscriptions) {
    let html = '<table><tr><th>Ключ</th><th>HWID</th><th>Срок</th><th>Действует до</th><th>Активна</th></tr>';
    for (const s of data.subscriptions) {
      html += '<tr><td>' + s.key + '</td><td>' + (s.hw_id||'—') + '</td><td>' + s.days + 'д</td><td>' + s.expires_at + '</td><td>' + (s.is_active ? 'Да' : 'Нет') + '</td></tr>';
    }
    html += '</table>';
    el.innerHTML = html;
  }
}
</script>
</body>
</html>"""
        self._send_html(html)

    # ─── API ─────────────────────────────────────

    def _api_validate_key(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}
        except Exception:
            self._send_json({"error": "Invalid JSON"}, 400)
            return

        result = self.db.validate_key(
            body.get("key", ""),
            body.get("hwid", ""),
        )
        self._send_json(result)

    def _api_create_key(self):
        if not self._check_auth():
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}
        except Exception:
            self._send_json({"error": "Invalid JSON"}, 400)
            return

        days = int(body.get("days", 1))
        if days not in (1, 7, 30):
            self._send_json({"error": "Допускается только 1, 7 или 30 дней"}, 400)
            return

        result = self.db.create_key(body.get("hwid", ""), days)
        self._send_json(result)

    def _api_deactivate_key(self):
        if not self._check_auth():
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}
        except Exception:
            self._send_json({"error": "Invalid JSON"}, 400)
            return

        result = self.db.deactivate_key(body.get("key", ""))
        self._send_json(result)

    def _api_list_keys(self):
        if not self._check_auth():
            return
        self._send_json({"subscriptions": self.db.list_subscriptions()})

    def _api_download_link(self):
        self._send_json({"url": DOWNLOAD_URL})

    def _admin_login(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}
        except Exception:
            self._send_json({"error": "Invalid JSON"}, 400)
            return

        if body.get("key") == ADMIN_KEY:
            import secrets
            token = secrets.token_hex(16)
            self._send_json({"success": True, "token": token})
        else:
            self._send_json({"success": False, "error": "Неверный ключ"}, 403)

    # ─── Helpers ─────────────────────────────────

    def _check_auth(self) -> bool:
        token = self.headers.get("Authorization", "")
        # Упрощённая авторизация
        if not token:
            self._send_json({"error": "Unauthorized"}, 401)
            return False
        return True

    def _send_json(self, data: dict, status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode())

    def _send_html(self, html: str):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def log_message(self, format, *args):
        logger.debug(f"Web: {format % args}")


def run_server(host: str = "127.0.0.1", port: int = 8080):
    server = HTTPServer((host, port), JarvisWebHandler)
    logger.info(f"Web-сервер запущен: http://{host}:{port}")
    server.serve_forever()


def start_web_server():
    """Запускает веб-сервер в отдельном потоке."""
    t = Thread(target=run_server, name="jarvis-web", daemon=True)
    t.start()
    return t
