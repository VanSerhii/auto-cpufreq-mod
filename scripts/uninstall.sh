#!/bin/bash
set -e
if [ "$EUID" -ne 0 ]; then
    echo "Запустите от имени суперпользователя: sudo ./uninstall.sh"
    exit 1
fi
systemctl stop auto-cpufreq.service 2>/dev/null || true
systemctl disable auto-cpufreq.service 2>/dev/null || true
rm -rf /opt/auto-cpufreq /usr/share/gnome-shell/extensions/auto-cpufreq-mod@VanSerhii
rm -f /usr/share/applications/*auto-cpufreq* /etc/sudoers.d/zz-amd-freq /etc/systemd/system/auto-cpufreq.service
rm -f /usr/local/bin/set-amd-freq /usr/local/bin/upgrade-upstream-core /usr/local/bin/save-cpufreq-conf /usr/bin/auto-cpufreq* /usr/local/bin/auto-cpufreq*
systemctl daemon-reload
echo "✅ auto-cpufreq mod by VanSerhii полностью удалён."
