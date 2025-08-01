#!/bin/bash

# Скрипт развертывания бота Почемуландия на VPS
# Автор: AI Assistant
# Версия: 1.0

set -e

echo "🚀 Начинаем развертывание бота Почемуландия..."

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Функция для логирования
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

# Обновляем систему
log "Обновляем систему..."
apt update && apt upgrade -y

# Устанавливаем необходимые пакеты
log "Устанавливаем необходимые пакеты..."
apt install -y \
    curl \
    wget \
    git \
    docker.io \
    docker-compose \
    nginx \
    certbot \
    python3-certbot-nginx \
    wireguard \
    wireguard-tools \
    qrencode \
    htop \
    fail2ban \
    ufw

# Запускаем и включаем Docker
log "Настраиваем Docker..."
systemctl start docker
systemctl enable docker

# Создаем пользователя для бота
log "Создаем пользователя bot..."
useradd -m -s /bin/bash bot || true
usermod -aG docker bot

# Создаем директории
log "Создаем необходимые директории..."
mkdir -p /opt/pochemulandia
mkdir -p /opt/pochemulandia/logs
mkdir -p /opt/pochemulandia/data
mkdir -p /opt/pochemulandia/ssl
mkdir -p /opt/pochemulandia/admin-dashboard

# Копируем файлы проекта
log "Копируем файлы проекта..."
cp -r . /opt/pochemulandia/
chown -R bot:bot /opt/pochemulandia

# Настраиваем firewall
log "Настраиваем firewall..."
ufw --force enable
ufw allow ssh
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow 51820/udp  # WireGuard порт

# Настраиваем fail2ban
log "Настраиваем fail2ban..."
systemctl start fail2ban
systemctl enable fail2ban

# Создаем systemd сервис для автозапуска
log "Создаем systemd сервис..."
cat > /etc/systemd/system/pochemulandia.service << EOF
[Unit]
Description=Pochemulandia Bot
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/pochemulandia
ExecStart=/usr/bin/docker-compose up -d
ExecStop=/usr/bin/docker-compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
EOF

# Перезагружаем systemd и включаем сервис
systemctl daemon-reload
systemctl enable pochemulandia

# Создаем скрипт для управления ботом
cat > /usr/local/bin/pochemulandia << EOF
#!/bin/bash
case "\$1" in
    start)
        systemctl start pochemulandia
        ;;
    stop)
        systemctl stop pochemulandia
        ;;
    restart)
        systemctl restart pochemulandia
        ;;
    status)
        systemctl status pochemulandia
        ;;
    logs)
        docker-compose -f /opt/pochemulandia/docker-compose.yml logs -f
        ;;
    update)
        cd /opt/pochemulandia
        git pull
        docker-compose down
        docker-compose build --no-cache
        docker-compose up -d
        ;;
    *)
        echo "Использование: pochemulandia {start|stop|restart|status|logs|update}"
        exit 1
        ;;
esac
EOF

chmod +x /usr/local/bin/pochemulandia

# Создаем скрипт для бэкапов
cat > /usr/local/bin/backup-bot << EOF
#!/bin/bash
BACKUP_DIR="/opt/backups"
DATE=\$(date +%Y%m%d_%H%M%S)
mkdir -p \$BACKUP_DIR

# Бэкап базы данных
if [ -f "/opt/pochemulandia/data/pochemulandia_simple.db" ]; then
    cp /opt/pochemulandia/data/pochemulandia_simple.db \$BACKUP_DIR/pochemulandia_db_\$DATE.db
    echo "Бэкап базы данных создан: \$BACKUP_DIR/pochemulandia_db_\$DATE.db"
fi

# Бэкап логов
tar -czf \$BACKUP_DIR/logs_\$DATE.tar.gz /opt/pochemulandia/logs/
echo "Бэкап логов создан: \$BACKUP_DIR/logs_\$DATE.tar.gz"

# Удаляем старые бэкапы (старше 7 дней)
find \$BACKUP_DIR -name "*.db" -mtime +7 -delete
find \$BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete
EOF

chmod +x /usr/local/bin/backup-bot

# Добавляем бэкап в cron
(crontab -l 2>/dev/null; echo "0 2 * * * /usr/local/bin/backup-bot") | crontab -

log "✅ Развертывание завершено!"
echo ""
echo "📋 Следующие шаги:"
echo "1. Настройте переменные окружения в /opt/pochemulandia/.env"
echo "2. Настройте WireGuard VPN: /opt/pochemulandia/setup-vpn.sh"
echo "3. Настройте домен: /opt/pochemulandia/setup-domain.sh"
echo "4. Запустите бота: pochemulandia start"
echo ""
echo "🔧 Команды управления:"
echo "  pochemulandia start   - запустить бота"
echo "  pochemulandia stop    - остановить бота"
echo "  pochemulandia restart - перезапустить бота"
echo "  pochemulandia status  - статус бота"
echo "  pochemulandia logs    - просмотр логов"
echo "  pochemulandia update  - обновить бота"
echo ""
echo "💾 Бэкапы:"
echo "  backup-bot            - создать бэкап"
echo "  Автоматически каждый день в 2:00" 