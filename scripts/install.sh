#!/bin/bash
set -e
if [ "$EUID" -ne 0 ]; then
    echo "Запустите от имени суперпользователя: sudo ./install.sh"
    exit 1
fi

echo "🚀 Установка auto-cpufreq mod by VanSerhii v3.2.0-11..."

# 1. Установка системных зависимостей под текущий дистрибутив
if command -v dnf >/dev/null 2>&1; then
    echo "📦 Обнаружена Fedora / RHEL — установка зависимостей через dnf..."
    dnf install -y python3 python3-gobject python3-cairo gtk3 gdk-pixbuf2 libappindicator-gtk3 gnome-extensions-app 2>/dev/null || true
elif command -v apt-get >/dev/null 2>&1; then
    echo "📦 Обнаружена Debian / Ubuntu — установка зависимостей через apt..."
    apt-get update -qq
    apt-get install -y python3 python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 2>/dev/null || true
elif command -v pacman >/dev/null 2>&1; then
    echo "📦 Обнаружена Arch Linux — установка зависимостей через pacman..."
    pacman -Sy --noconfirm python python-gobject python-cairo gtk3 gdk-pixbuf2 2>/dev/null || true
elif command -v zypper >/dev/null 2>&1; then
    echo "📦 Обнаружена openSUSE — установка зависимостей через zypper..."
    zypper install -y python3 python3-gobject python3-gobject-cairo gtk3 2>/dev/null || true
fi

# 2. Копирование файлов в систему
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ -d "$SCRIPT_DIR/opt" ] && cp -af "$SCRIPT_DIR/opt/"* /opt/
[ -d "$SCRIPT_DIR/usr" ] && cp -af "$SCRIPT_DIR/usr/"* /usr/
[ -d "$SCRIPT_DIR/etc" ] && cp -af "$SCRIPT_DIR/etc/"* /etc/

chmod 440 /etc/sudoers.d/zz-amd-freq 2>/dev/null || true
chmod +x /usr/local/bin/set-amd-freq /usr/local/bin/upgrade-upstream-core /usr/local/bin/save-cpufreq-conf /usr/bin/auto-cpufreq* /usr/local/bin/auto-cpufreq* 2>/dev/null || true

# 3. Пересоздание venv при несовпадении версии системного Python (например, в Fedora)
SYS_PY=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
if [ ! -d "/opt/auto-cpufreq/current/venv/lib/python${SYS_PY}" ]; then
    echo "🔧 Адаптация Python venv под системный Python ${SYS_PY}..."
    OLD_BIN="/opt/auto-cpufreq/current/venv/bin"
    mkdir -p /tmp/acf_mod_backup
    cp -f "$OLD_BIN"/*.py /tmp/acf_mod_backup/ 2>/dev/null || true
    python3 -m venv --system-site-packages /opt/auto-cpufreq/current/venv
    /opt/auto-cpufreq/current/venv/bin/pip install --quiet psutil distro click requests 2>/dev/null || true
    cp -f /tmp/acf_mod_backup/*.py /opt/auto-cpufreq/current/venv/bin/ 2>/dev/null || true
    rm -rf /tmp/acf_mod_backup
fi

/opt/auto-cpufreq/current/venv/bin/auto-cpufreq --install 2>/dev/null || true
systemctl daemon-reload
systemctl enable --now auto-cpufreq.service 2>/dev/null || true

# 4. Включение виджетов GNOME Shell
REAL_USER="${SUDO_USER:-$(logname 2>/dev/null || id -nu 1000 2>/dev/null || echo "")}"
if [ -n "$REAL_USER" ] && [ -d "/home/$REAL_USER" ]; then
    REAL_UID=$(id -u "$REAL_USER" 2>/dev/null || echo "1000")
    BUS="unix:path=/run/user/${REAL_UID}/bus"
    if [ -S "/run/user/${REAL_UID}/bus" ]; then
        sudo -u "$REAL_USER" DBUS_SESSION_BUS_ADDRESS="$BUS" XDG_RUNTIME_DIR="/run/user/${REAL_UID}" gsettings set org.gnome.shell disable-user-extensions false 2>/dev/null || true
        sudo -u "$REAL_USER" DBUS_SESSION_BUS_ADDRESS="$BUS" XDG_RUNTIME_DIR="/run/user/${REAL_UID}" gnome-extensions enable auto-cpufreq-mod@VanSerhii 2>/dev/null || true
    fi
fi

gtk-update-icon-cache -f -t /usr/share/icons/hicolor 2>/dev/null || true
update-desktop-database /usr/share/applications/ 2>/dev/null || true
echo "✅ Установка завершена! Если виджет GNOME не появился сразу — перезайдите в сессию (Log Out -> Log In)."
