#!/bin/bash

# Скрипт настройки домена pochemulandia.online
# Автор: AI Assistant
# Версия: 1.0

set -e

echo "🌐 Настраиваем домен pochemulandia.online..."

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

error() {
    echo -e "${RED}[ОШИБКА] $1${NC}"
    exit 1
}

warning() {
    echo -e "${YELLOW}[ПРЕДУПРЕЖДЕНИЕ] $1${NC}"
}

# Проверяем, что мы root
if [ "$EUID" -ne 0 ]; then
    error "Этот скрипт должен запускаться от имени root"
fi

DOMAIN="pochemulandia.online"

# Создаем конфигурацию Nginx
log "Создаем конфигурацию Nginx..."
cat > /etc/nginx/sites-available/$DOMAIN << EOF
server {
    listen 80;
    server_name $DOMAIN www.$DOMAIN;
    
    # Редирект на HTTPS
    return 301 https://\$server_name\$request_uri;
}

server {
    listen 443 ssl http2;
    server_name $DOMAIN www.$DOMAIN;
    
    # SSL конфигурация
    ssl_certificate /etc/letsencrypt/live/$DOMAIN/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$DOMAIN/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;
    
    # Безопасность
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    
    # Логи
    access_log /var/log/nginx/$DOMAIN.access.log;
    error_log /var/log/nginx/$DOMAIN.error.log;
    
    # Статические файлы
    location / {
        root /opt/pochemulandia/admin-dashboard;
        index index.html;
        try_files \$uri \$uri/ /index.html;
        
        # Кэширование
        location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg)$ {
            expires 1y;
            add_header Cache-Control "public, immutable";
        }
    }
    
    # API для мониторинга
    location /api/ {
        proxy_pass http://localhost:8080;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
    
    # Health check
    location /health {
        proxy_pass http://localhost:8080/health;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF

# Активируем сайт
log "Активируем сайт..."
ln -sf /etc/nginx/sites-available/$DOMAIN /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Проверяем конфигурацию Nginx
log "Проверяем конфигурацию Nginx..."
nginx -t

# Перезапускаем Nginx
log "Перезапускаем Nginx..."
systemctl restart nginx

# Получаем SSL сертификат
log "Получаем SSL сертификат..."
certbot --nginx -d $DOMAIN -d www.$DOMAIN --non-interactive --agree-tos --email admin@$DOMAIN

# Создаем простой админ-дашборд
log "Создаем админ-дашборд..."
cat > /opt/pochemulandia/admin-dashboard/index.html << 'EOF'
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Почемуландия - Админ панель</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            box-shadow: 0 20px 40px rgba(0,0,0,0.1);
            overflow: hidden;
        }
        
        .header {
            background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        
        .header h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        
        .header p {
            font-size: 1.2em;
            opacity: 0.9;
        }
        
        .content {
            padding: 30px;
        }
        
        .status-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        
        .status-card {
            background: #f8f9fa;
            border-radius: 10px;
            padding: 20px;
            border-left: 4px solid #4facfe;
        }
        
        .status-card h3 {
            color: #333;
            margin-bottom: 10px;
        }
        
        .status-indicator {
            display: inline-block;
            width: 12px;
            height: 12px;
            border-radius: 50%;
            margin-right: 8px;
        }
        
        .status-online {
            background: #28a745;
        }
        
        .status-offline {
            background: #dc3545;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 30px;
        }
        
        .stat-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-radius: 10px;
            padding: 20px;
            text-align: center;
        }
        
        .stat-number {
            font-size: 2em;
            font-weight: bold;
            margin-bottom: 5px;
        }
        
        .stat-label {
            opacity: 0.9;
        }
        
        .actions {
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
        }
        
        .btn {
            padding: 12px 24px;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 1em;
            transition: all 0.3s ease;
            text-decoration: none;
            display: inline-block;
        }
        
        .btn-primary {
            background: #4facfe;
            color: white;
        }
        
        .btn-primary:hover {
            background: #3a8bfe;
            transform: translateY(-2px);
        }
        
        .btn-secondary {
            background: #6c757d;
            color: white;
        }
        
        .btn-secondary:hover {
            background: #5a6268;
            transform: translateY(-2px);
        }
        
        .logs {
            background: #f8f9fa;
            border-radius: 10px;
            padding: 20px;
            margin-top: 20px;
        }
        
        .logs h3 {
            margin-bottom: 15px;
            color: #333;
        }
        
        .log-content {
            background: #2d3748;
            color: #e2e8f0;
            padding: 15px;
            border-radius: 8px;
            font-family: 'Courier New', monospace;
            font-size: 0.9em;
            max-height: 300px;
            overflow-y: auto;
        }
        
        @media (max-width: 768px) {
            .header h1 {
                font-size: 2em;
            }
            
            .status-grid {
                grid-template-columns: 1fr;
            }
            
            .stats-grid {
                grid-template-columns: repeat(2, 1fr);
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🤖 Почемуландия</h1>
            <p>Админ панель управления ботом</p>
        </div>
        
        <div class="content">
            <div class="status-grid">
                <div class="status-card">
                    <h3>Статус бота</h3>
                    <p><span class="status-indicator status-online" id="bot-status"></span><span id="bot-status-text">Проверяется...</span></p>
                </div>
                
                <div class="status-card">
                    <h3>OpenAI API</h3>
                    <p><span class="status-indicator" id="openai-status"></span><span id="openai-status-text">Проверяется...</span></p>
                </div>
                
                <div class="status-card">
                    <h3>VPN соединение</h3>
                    <p><span class="status-indicator" id="vpn-status"></span><span id="vpn-status-text">Проверяется...</span></p>
                </div>
            </div>
            
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-number" id="users-count">-</div>
                    <div class="stat-label">Активных пользователей</div>
                </div>
                
                <div class="stat-card">
                    <div class="stat-number" id="questions-count">-</div>
                    <div class="stat-label">Вопросов сегодня</div>
                </div>
                
                <div class="stat-card">
                    <div class="stat-number" id="uptime">-</div>
                    <div class="stat-label">Время работы</div>
                </div>
                
                <div class="stat-card">
                    <div class="stat-number" id="memory-usage">-</div>
                    <div class="stat-label">Использование памяти</div>
                </div>
            </div>
            
            <div class="actions">
                <button class="btn btn-primary" onclick="restartBot()">🔄 Перезапустить бота</button>
                <button class="btn btn-secondary" onclick="checkStatus()">🔍 Проверить статус</button>
                <button class="btn btn-secondary" onclick="viewLogs()">📋 Показать логи</button>
                <a href="/api/backup" class="btn btn-secondary">💾 Создать бэкап</a>
            </div>
            
            <div class="logs" id="logs-section" style="display: none;">
                <h3>Последние логи</h3>
                <div class="log-content" id="log-content">
                    Загрузка логов...
                </div>
            </div>
        </div>
    </div>
    
    <script>
        // Функции для работы с API
        async function checkStatus() {
            try {
                const response = await fetch('/api/status');
                const data = await response.json();
                
                updateStatus('bot-status', 'bot-status-text', data.bot_status === 'online');
                updateStatus('openai-status', 'openai-status-text', data.openai_status === 'available');
                updateStatus('vpn-status', 'vpn-status-text', data.vpn_status === 'connected');
                
                document.getElementById('users-count').textContent = data.users_count || '-';
                document.getElementById('questions-count').textContent = data.questions_today || '-';
                document.getElementById('uptime').textContent = data.uptime || '-';
                document.getElementById('memory-usage').textContent = data.memory_usage || '-';
                
            } catch (error) {
                console.error('Ошибка при проверке статуса:', error);
            }
        }
        
        function updateStatus(indicatorId, textId, isOnline) {
            const indicator = document.getElementById(indicatorId);
            const text = document.getElementById(textId);
            
            if (isOnline) {
                indicator.className = 'status-indicator status-online';
                text.textContent = 'Онлайн';
            } else {
                indicator.className = 'status-indicator status-offline';
                text.textContent = 'Офлайн';
            }
        }
        
        async function restartBot() {
            if (confirm('Вы уверены, что хотите перезапустить бота?')) {
                try {
                    const response = await fetch('/api/restart', { method: 'POST' });
                    if (response.ok) {
                        alert('Бот перезапускается...');
                        setTimeout(checkStatus, 5000);
                    } else {
                        alert('Ошибка при перезапуске бота');
                    }
                } catch (error) {
                    alert('Ошибка при перезапуске бота');
                }
            }
        }
        
        async function viewLogs() {
            const logsSection = document.getElementById('logs-section');
            const logContent = document.getElementById('log-content');
            
            if (logsSection.style.display === 'none') {
                logsSection.style.display = 'block';
                logContent.textContent = 'Загрузка логов...';
                
                try {
                    const response = await fetch('/api/logs');
                    const logs = await response.text();
                    logContent.textContent = logs;
                } catch (error) {
                    logContent.textContent = 'Ошибка при загрузке логов';
                }
            } else {
                logsSection.style.display = 'none';
            }
        }
        
        // Автоматическая проверка статуса каждые 30 секунд
        setInterval(checkStatus, 30000);
        
        // Первоначальная проверка
        checkStatus();
    </script>
</body>
</html>
EOF

# Создаем скрипт для обновления SSL сертификатов
cat > /usr/local/bin/renew-ssl << 'EOF'
#!/bin/bash
# Обновление SSL сертификатов
certbot renew --quiet
systemctl reload nginx
EOF

chmod +x /usr/local/bin/renew-ssl

# Добавляем обновление SSL в cron
(crontab -l 2>/dev/null; echo "0 12 * * * /usr/local/bin/renew-ssl") | crontab -

log "✅ Домен $DOMAIN настроен!"
echo ""
echo "🌐 Ваш админ-дашборд доступен по адресу:"
echo "   https://$DOMAIN"
echo ""
echo "🔧 Команды управления:"
echo "  systemctl status nginx     - статус веб-сервера"
echo "  systemctl restart nginx    - перезапустить веб-сервер"
echo "  certbot certificates       - список SSL сертификатов"
echo "  renew-ssl                  - обновить SSL сертификаты"
echo ""
echo "📋 Следующие шаги:"
echo "1. Убедитесь, что DNS записи домена указывают на IP вашего сервера"
echo "2. Проверьте доступность сайта: https://$DOMAIN"
echo "3. Настройте уведомления в админ-панели" 