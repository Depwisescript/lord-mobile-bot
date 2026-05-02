# 🏰 Lords Mobile Bot

Bot de automatización para Lords Mobile usando **Python + ADB + OpenCV** con técnicas anti-detección avanzadas.

> ⚠️ **DISCLAIMER**: Este proyecto es solo con fines educativos. La automatización de juegos viola los Términos de Servicio de IGG y puede resultar en ban permanente de la cuenta. **NUNCA uses tu cuenta principal.**

## 🏗️ Arquitectura

```
☁️ VPS 4GB RAM
┌──────────────────────────────────────────┐
│  🐳 Redroid (Android 11 en Docker)  ~2GB │
│     └── 🎮 Lords Mobile                  │
│                                          │
│  🐍 Bot Brain (Python)              ~300MB│
│     ├── 👁️ OpenCV — Visión               │
│     ├── 📝 Tesseract — OCR               │
│     ├── 🧠 State Machine — Decisiones    │
│     ├── 🖱️ ADB Humanizer — Anti-detección│
│     └── 🤖 Telegram — Control remoto     │
└──────────────────────────────────────────┘
```

## ✨ Features

- **Auto-Gathering**: Envía tropas a recolectar recursos automáticamente
- **Monster Hunt**: Caza monstruos automáticamente
- **Resource Collection**: Recolecta recursos de edificios del turf
- **Shield Monitor**: Alerta cuando el shield está por expirar
- **Daily Quests**: Reclama recompensas diarias
- **Telegram Control**: Control remoto completo via Telegram
- **Anti-Detección**: Humanización de inputs, sesiones realistas, errores simulados

## 🛡️ Técnicas Anti-Detección

| Técnica | Descripción |
|---------|-------------|
| **Gaussian Offsets** | Coordenadas de toque varían ±8px con distribución normal |
| **Variable Delays** | Pausas entre acciones siguen distribución normal, no uniforme |
| **Session Limits** | Sesiones de 2-4 horas con pausas largas entre ellas |
| **Rest Days** | 1-2 días de inactividad por semana (aleatorios) |
| **Simulated Mistakes** | 5% de probabilidad de "tap accidental" y retry |
| **Map Scrolling** | Scroll exploratorio antes de seleccionar objetivos |
| **Time Variance** | ±30 min de variación en horarios de sesión |

## 📋 Requisitos

- **VPS**: Ubuntu 24.04 con 4GB RAM (KVM, no OpenVZ)
- **Kernel modules**: `binder_linux` (para Redroid)
- **Docker**: Para ejecutar Android en container
- **Python 3.10+**

## 🚀 Instalación

### 1. Clonar el proyecto
```bash
cd /opt
git clone <repo> lords-mobile-bot
cd lords-mobile-bot
```

### 2. Ejecutar instalador
```bash
sudo bash setup/install.sh
```

Esto instala: Docker, Redroid, ADB tools, Python venv, dependencias, swap, servicio systemd.

### 3. Instalar Lords Mobile APK
```bash
sudo bash setup/install_game.sh
```

### 4. Configurar Telegram Bot
Editar `config/settings.yaml`:
```yaml
telegram:
  token: "YOUR_BOT_TOKEN"
  admin_ids: [YOUR_TELEGRAM_ID]
```

### 5. Capturar Templates
El bot necesita imágenes de referencia para reconocer la UI del juego.
Ver sección "Calibración de Templates" más abajo.

### 6. Iniciar el bot
```bash
# Manual
source venv/bin/activate
python src/main.py

# Como servicio
sudo systemctl start lords-bot
sudo systemctl enable lords-bot
```

## ⚙️ Configuración

### `config/settings.yaml`
Configuración general: conexión ADB, visión, Telegram, preferencias del juego.

### `config/schedules.yaml`
Horarios de actividad y parámetros anti-detección.

### `config/tasks.yaml`
Prioridad y comportamiento de cada tarea automatizada.

## 📸 Calibración de Templates

El bot usa **template matching** (comparación de imágenes) para encontrar botones y elementos del juego. Necesitas capturar screenshots de tu juego y recortar las imágenes de referencia.

### Capturar screenshots:
```bash
adb -s localhost:5555 shell screencap -p > screenshot.png
```

### Templates necesarios:
```
templates/
├── buttons/
│   ├── btn_map.png          # Botón para ir al mapa
│   ├── btn_turf.png         # Botón para volver al turf
│   ├── btn_gather.png       # Botón "Gather" en tiles
│   ├── btn_deploy.png       # Botón "Deploy" tropas
│   ├── btn_attack_monster.png
│   ├── btn_attack_confirm.png
│   ├── btn_claim.png
│   ├── btn_claim_all.png
│   ├── btn_use.png
│   ├── btn_confirm.png
│   ├── btn_quests.png
│   ├── btn_guild.png
│   ├── btn_items.png
│   └── close_x.png          # Botón cerrar (X)
├── icons/
│   ├── collect_icon.png     # Icono de recolección sobre edificios
│   ├── tile_food.png        # Tile de comida en el mapa
│   ├── tile_wood.png
│   ├── tile_stone.png
│   ├── tile_ore.png
│   ├── shield_icon.png      # Icono de shield activo
│   └── item_shield_8h.png
├── screens/
│   ├── turf_view.png        # Identificador de vista turf
│   ├── map_view.png         # Identificador de vista mapa
│   ├── loading_screen.png
│   └── popup_bg.png
└── monsters/
    ├── monster_lv1.png
    ├── monster_lv2.png
    └── monster_generic.png
```

## 🤖 Comandos de Telegram

| Comando | Descripción |
|---------|-------------|
| `/start` | Menú principal con botones |
| `/status` | Estado del bot y tareas |
| `/screenshot` | Captura de pantalla actual |
| `/pause` | Pausar bot |
| `/resume` | Reanudar bot |
| `/stop` | Detener bot |
| `/gather` | Ejecutar gathering |
| `/collect` | Recolectar recursos |
| `/hunt` | Monster hunt |
| `/shield` | Estado del shield |
| `/log` | Ver últimos logs |

## 📊 Monitoreo

```bash
# Logs en tiempo real
journalctl -u lords-bot -f

# Estado del container Redroid
docker compose logs -f

# ADB shell
adb -s localhost:5555 shell

# Ver pantalla (desde PC local con SSH tunnel)
ssh -L 5555:localhost:5555 user@vps-ip
scrcpy -s localhost:5555
```

## 🔧 Solución de Problemas

### Redroid no arranca
```bash
# Verificar kernel modules
lsmod | grep binder
grep binder /proc/filesystems

# Recargar módulos
sudo modprobe binder_linux devices="binder,hwbinder,vndbinder"
```

### ADB no conecta
```bash
adb kill-server
adb start-server
adb connect localhost:5555
```

### Bot no encuentra templates
1. Verifica que la resolución del emulador es 720x1280
2. Recaptura los templates con `adb shell screencap -p > screen.png`
3. Recorta los elementos con un editor de imágenes

## 📜 Licencia

Solo para uso educativo. No nos hacemos responsables del uso que se le dé.
