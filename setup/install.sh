#!/bin/bash
#===============================================================================
# Lords Mobile Bot - VPS Installation Script
# Installs Docker, Redroid, ADB tools, Python deps
# Tested on: Ubuntu 24.04 (AWS)
#===============================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

log() { echo -e "${GREEN}[✓]${NC} $1"; }
warn() { echo -e "${YELLOW}[⚠]${NC} $1"; }
err() { echo -e "${RED}[✗]${NC} $1"; }
info() { echo -e "${CYAN}[i]${NC} $1"; }

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo -e "${CYAN}"
echo "╔══════════════════════════════════════════════╗"
echo "║   Lords Mobile Bot - VPS Installer           ║"
echo "║   Ubuntu 24.04 + Docker + Redroid            ║"
echo "╚══════════════════════════════════════════════╝"
echo -e "${NC}"

# Check root
if [ "$EUID" -ne 0 ]; then
    err "Este script debe ejecutarse como root"
    exit 1
fi

#---------------------------------------
# 1. System packages
#---------------------------------------
info "Instalando paquetes del sistema..."
apt update -qq
apt install -y -qq \
    python3 python3-pip python3-venv \
    tesseract-ocr tesseract-ocr-eng \
    adb \
    wget curl jq \
    > /dev/null 2>&1
log "Paquetes del sistema instalados"

#---------------------------------------
# 2. Docker
#---------------------------------------
if ! command -v docker &>/dev/null; then
    info "Instalando Docker..."
    curl -fsSL https://get.docker.com | sh > /dev/null 2>&1
    systemctl enable docker
    systemctl start docker
    log "Docker instalado"
else
    log "Docker ya está instalado"
fi

# Docker Compose (plugin)
if ! docker compose version &>/dev/null; then
    info "Instalando Docker Compose plugin..."
    apt install -y -qq docker-compose-plugin > /dev/null 2>&1
    log "Docker Compose instalado"
else
    log "Docker Compose ya está instalado"
fi

#---------------------------------------
# 3. Kernel modules
#---------------------------------------
info "Cargando kernel modules..."

# Binder
if ! grep -q binder /proc/filesystems 2>/dev/null; then
    modprobe binder_linux devices="binder,hwbinder,vndbinder"
fi

if grep -q binder /proc/filesystems; then
    log "binder_linux cargado"
else
    err "No se pudo cargar binder_linux"
    exit 1
fi

# Make persistent across reboots
if ! grep -q "binder_linux" /etc/modules-load.d/redroid.conf 2>/dev/null; then
    echo "binder_linux" > /etc/modules-load.d/redroid.conf
    # Module options
    echo 'options binder_linux devices="binder,hwbinder,vndbinder"' > /etc/modprobe.d/redroid.conf
    log "Módulos configurados para persistir tras reboot"
fi

#---------------------------------------
# 4. Swap (safety net for 4GB RAM)
#---------------------------------------
if ! swapon --show | grep -q "/swapfile"; then
    info "Creando swap de 2GB..."
    if [ ! -f /swapfile ]; then
        fallocate -l 2G /swapfile
        chmod 600 /swapfile
        mkswap /swapfile
    fi
    swapon /swapfile
    if ! grep -q "/swapfile" /etc/fstab; then
        echo "/swapfile none swap sw 0 0" >> /etc/fstab
    fi
    log "Swap de 2GB activado"
else
    log "Swap ya está activo"
fi

#---------------------------------------
# 5. Python virtual environment
#---------------------------------------
info "Configurando entorno Python..."
VENV_DIR="$PROJECT_DIR/venv"
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
fi
source "$VENV_DIR/bin/activate"
pip install --quiet --upgrade pip
pip install --quiet -r "$PROJECT_DIR/requirements.txt"
deactivate
log "Entorno Python configurado"

#---------------------------------------
# 6. Start Redroid
#---------------------------------------
info "Iniciando Redroid (Android en Docker)..."
cd "$PROJECT_DIR"
docker compose pull 2>/dev/null || true
docker compose up -d

# Wait for boot
info "Esperando que Android arranque (puede tomar 30-60s)..."
sleep 10

# Connect ADB
MAX_RETRIES=12
for i in $(seq 1 $MAX_RETRIES); do
    if adb connect localhost:5555 2>/dev/null | grep -q "connected"; then
        log "ADB conectado a Redroid"
        break
    fi
    if [ $i -eq $MAX_RETRIES ]; then
        warn "ADB aún no conecta, puede necesitar más tiempo"
        warn "Intenta manualmente: adb connect localhost:5555"
    fi
    sleep 5
done

# Wait for full boot
info "Esperando boot completo de Android..."
for i in $(seq 1 30); do
    BOOT=$(adb -s localhost:5555 shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')
    if [ "$BOOT" = "1" ]; then
        log "Android completamente iniciado"
        break
    fi
    sleep 2
done

#---------------------------------------
# 7. Configure Android
#---------------------------------------
info "Configurando Android..."
# Disable animations for faster UI
adb -s localhost:5555 shell settings put global window_animation_scale 0 2>/dev/null || true
adb -s localhost:5555 shell settings put global transition_animation_scale 0 2>/dev/null || true
adb -s localhost:5555 shell settings put global animator_duration_scale 0 2>/dev/null || true
# Keep screen on
adb -s localhost:5555 shell settings put global stay_on_while_plugged_in 3 2>/dev/null || true
log "Android configurado"

#---------------------------------------
# 8. Create systemd service
#---------------------------------------
info "Creando servicio systemd para el bot..."
cat > /etc/systemd/system/lords-bot.service << EOF
[Unit]
Description=Lords Mobile Automation Bot
After=network.target docker.service
Requires=docker.service

[Service]
Type=simple
User=root
WorkingDirectory=$PROJECT_DIR
ExecStartPre=/sbin/modprobe binder_linux devices="binder,hwbinder,vndbinder"
ExecStart=$VENV_DIR/bin/python -u src/main.py
Restart=on-failure
RestartSec=30
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
log "Servicio systemd creado (lords-bot)"

#---------------------------------------
# Done
#---------------------------------------
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║   ✅ Instalación completada                  ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════╝${NC}"
echo ""
echo -e "  Redroid:    ${CYAN}docker compose logs -f${NC}"
echo -e "  ADB:        ${CYAN}adb -s localhost:5555 shell${NC}"
echo -e "  Bot:        ${CYAN}systemctl start lords-bot${NC}"
echo -e "  Logs:       ${CYAN}journalctl -u lords-bot -f${NC}"
echo ""
echo -e "  ${YELLOW}Siguiente paso: Instalar Lords Mobile APK${NC}"
echo -e "  ${CYAN}bash setup/install_game.sh${NC}"
