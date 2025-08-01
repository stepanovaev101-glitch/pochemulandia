#!/bin/bash

# Скрипт настройки WireGuard VPN для доступа к OpenAI
# Автор: AI Assistant
# Версия: 1.0

set -e

echo "🔒 Настраиваем WireGuard VPN для доступа к OpenAI..."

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

# Генерируем ключи WireGuard
log "Генерируем ключи WireGuard..."
cd /etc/wireguard
wg genkey | tee privatekey | wg pubkey > publickey

PRIVATE_KEY=$(cat privatekey)
PUBLIC_KEY=$(cat publickey)

# Создаем конфигурацию WireGuard
log "Создаем конфигурацию WireGuard..."
cat > /etc/wireguard/wg0.conf << EOF
[Interface]
PrivateKey = $PRIVATE_KEY
Address = 10.0.0.1/24
ListenPort = 51820
PostUp = iptables -A FORWARD -i wg0 -j ACCEPT; iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
PostDown = iptables -D FORWARD -i wg0 -j ACCEPT; iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE

# Включаем IP forwarding
EOF

# Включаем IP forwarding
echo 'net.ipv4.ip_forward=1' >> /etc/sysctl.conf
sysctl -p

# Запускаем WireGuard
log "Запускаем WireGuard..."
systemctl enable wg-quick@wg0
systemctl start wg-quick@wg0

# Создаем скрипт для проверки VPN
cat > /usr/local/bin/check-vpn << EOF
#!/bin/bash
# Проверяем доступность OpenAI через VPN
if curl -s --connect-timeout 10 https://api.openai.com/v1/models > /dev/null; then
    echo "✅ OpenAI доступен через VPN"
    exit 0
else
    echo "❌ OpenAI недоступен через VPN"
    exit 1
fi
EOF

chmod +x /usr/local/bin/check-vpn

# Создаем скрипт для перезапуска VPN
cat > /usr/local/bin/restart-vpn << EOF
#!/bin/bash
echo "🔄 Перезапускаем WireGuard VPN..."
systemctl restart wg-quick@wg0
sleep 5
/usr/local/bin/check-vpn
EOF

chmod +x /usr/local/bin/restart-vpn

# Добавляем мониторинг VPN в cron
(crontab -l 2>/dev/null; echo "*/5 * * * * /usr/local/bin/check-vpn || /usr/local/bin/restart-vpn") | crontab -

log "✅ WireGuard VPN настроен!"
echo ""
echo "🔑 Ваши ключи WireGuard:"
echo "Приватный ключ: $PRIVATE_KEY"
echo "Публичный ключ: $PUBLIC_KEY"
echo ""
echo "📋 Следующие шаги:"
echo "1. Настройте VPN-сервер за границей"
echo "2. Добавьте публичный ключ сервера в конфигурацию"
echo "3. Протестируйте подключение: check-vpn"
echo ""
echo "🔧 Команды управления:"
echo "  systemctl status wg-quick@wg0  - статус VPN"
echo "  systemctl restart wg-quick@wg0 - перезапустить VPN"
echo "  check-vpn                      - проверить доступность OpenAI"
echo "  restart-vpn                    - перезапустить VPN при проблемах" 