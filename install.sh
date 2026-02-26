#!/usr/bin/env bash
# SugarPapi install script for Raspberry Pi OS Lite (64-bit, Bookworm)
# Run as root: sudo bash install.sh

set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVICE_NAME="sugarpapi"
PI_USER="${SUDO_USER:-pi}"

echo "==> Installing system packages..."
apt-get update -qq
apt-get install -y \
    cage \
    network-manager \
    python3-pip \
    python3-pyqt6 \
    fonts-jetbrains-mono \
    libgl1 \
    libgles2 \
    --no-install-recommends

echo "==> Configuring NetworkManager..."
# Disable dhcpcd and enable NetworkManager
systemctl disable dhcpcd 2>/dev/null || true
systemctl enable NetworkManager
systemctl start NetworkManager

echo "==> Installing Python dependencies..."
pip3 install --break-system-packages -r "$APP_DIR/requirements.txt"

echo "==> Configuring Waveshare 5.5\" AMOLED display..."
CONFIG_FILE="/boot/firmware/config.txt"
if ! grep -q "sugarpapi" "$CONFIG_FILE"; then
    cat >> "$CONFIG_FILE" << 'EOF'

# SugarPapi — Waveshare 5.5" AMOLED display
hdmi_group=2
hdmi_mode=87
hdmi_cvt=1080 1920 60 6 0 0 0
hdmi_drive=2
display_rotate=1
EOF
    echo "    Display config written to $CONFIG_FILE"
else
    echo "    Display config already present — skipping"
fi

echo "==> Installing systemd service..."
# Update user in service file
sed "s/User=pi/User=$PI_USER/g" "$APP_DIR/sugarpapi.service" \
    | sed "s|/home/pi|/home/$PI_USER|g" \
    > /etc/systemd/system/$SERVICE_NAME.service

systemctl daemon-reload
systemctl enable $SERVICE_NAME
echo "    Service enabled: $SERVICE_NAME"

echo "==> Configuring auto-login for user $PI_USER..."
raspi-config nonint do_boot_behaviour B2 2>/dev/null || true

echo ""
echo "======================================"
echo " SugarPapi installation complete!"
echo "======================================"
echo ""
echo " Reboot to start the display:"
echo "   sudo reboot"
echo ""
echo " To check status after reboot:"
echo "   sudo systemctl status sugarpapi"
echo ""
echo " To view logs:"
echo "   journalctl -u sugarpapi -f"
echo ""
