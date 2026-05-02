#!/bin/bash
#===============================================================================
# Lords Mobile Bot - Game APK Installer
# Downloads and installs Lords Mobile into Redroid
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

ADB_DEVICE="localhost:5555"

echo -e "${CYAN}"
echo "╔══════════════════════════════════════════════╗"
echo "║   Lords Mobile - APK Installer               ║"
echo "╚══════════════════════════════════════════════╝"
echo -e "${NC}"

# Check ADB connection
if ! adb -s "$ADB_DEVICE" get-state &>/dev/null; then
    err "Redroid no está conectado. Ejecuta primero: adb connect $ADB_DEVICE"
    exit 1
fi
log "ADB conectado a $ADB_DEVICE"

# Check if game is already installed
if adb -s "$ADB_DEVICE" shell pm list packages 2>/dev/null | grep -q "com.igg.android.lordsmobile"; then
    warn "Lords Mobile ya está instalado"
    echo -n "¿Reinstalar? (y/N): "
    read -r REPLY
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 0
    fi
fi

echo ""
echo -e "${YELLOW}═══════════════════════════════════════════════${NC}"
echo -e "${YELLOW}  INSTRUCCIONES:${NC}"
echo -e "${YELLOW}  Lords Mobile no se puede descargar directamente${NC}"
echo -e "${YELLOW}  desde la línea de comandos. Opciones:${NC}"
echo -e "${YELLOW}═══════════════════════════════════════════════${NC}"
echo ""
echo -e "  ${CYAN}Opción 1: Descargar APK manualmente${NC}"
echo -e "    1. Descarga el APK desde apkpure.com o apkmirror.com"
echo -e "    2. Súbelo a la VPS con scp:"
echo -e "       ${GREEN}scp lords-mobile.apk user@tu-vps:/tmp/${NC}"
echo -e "    3. Instálalo con:"
echo -e "       ${GREEN}adb -s $ADB_DEVICE install /tmp/lords-mobile.apk${NC}"
echo ""
echo -e "  ${CYAN}Opción 2: Usar Google Play (si tienes GApps)${NC}"
echo -e "    1. Conecta vía scrcpy desde tu PC local:"
echo -e "       ${GREEN}ssh -L 5555:localhost:5555 user@tu-vps${NC}"
echo -e "       ${GREEN}scrcpy -s localhost:5555${NC}"
echo -e "    2. Abre Play Store y busca Lords Mobile"
echo ""
echo -e "  ${CYAN}Opción 3: Instalar APK desde URL${NC}"

echo -n "¿Tienes un APK listo? Ingresa la ruta (o 'skip'): "
read -r APK_PATH

if [ "$APK_PATH" != "skip" ] && [ -f "$APK_PATH" ]; then
    info "Instalando APK..."
    adb -s "$ADB_DEVICE" install "$APK_PATH"
    log "Lords Mobile instalado"
    
    # Launch the game
    info "Lanzando Lords Mobile..."
    adb -s "$ADB_DEVICE" shell am start -n com.igg.android.lordsmobile/com.igg.android.lordsmobile.MainActivity
    log "Juego lanzado"
else
    info "Puedes instalar el APK más tarde con:"
    echo -e "  ${GREEN}adb -s $ADB_DEVICE install /ruta/al/lords-mobile.apk${NC}"
fi
