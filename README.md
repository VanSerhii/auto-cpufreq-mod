# ⚡ auto-cpufreq mod by VanSerhii (v3.2.0-11)

Advanced GUI & intelligent power/frequency optimizer for Linux laptops and desktops, built on top of [AdnanHodzic/auto-cpufreq](https://github.com).

## ✨ Key Features / Основные возможности
* **3-Lane Smooth Cairo Live Telemetry:** Real-time anti-aliased graphs for CPU Frequency (`GHz`), Temperature (`°C`), and Package Power (`W`) with interactive hover inspection.
* **Vendor CPU Specs Card:** Auto-detects Intel / AMD / ARM processors with authentic brand badge, TDP, TjMax, and live session Min/Max temperatures.
* **Smart Guard:** Thermal protection (`85 °C`), automatic AC / Battery profile switching, and Game / Heavy Load Boost.
* **Dedicated Power & Voltage Monitor:** Real-time CPU Core Voltage (`V`), Package Power (`W`), Battery discharge rate, and Peak/CSV telemetry export.
* **Logical Hardware / Software System Info:** Clean split view of Hardware (Device, CPU, Cores, Arch, GPU, RAM) and Software (Distro, Kernel, Desktop/Wayland, CPU Driver, Uptime).
* **10 Built-in UI Skins & 11 Languages:** Instant live theme switching (`Aurora Pro`, `Carbon`, `Ruby`, `Sapphire`, `Neon`, `Cyberpunk`, `Matrix`, `Fallout Pip-Boy`, `Modern`, `Standard`) with full HiDPI auto-scaling.
* **GNOME Shell Top Bar & Quick Settings Widget:** Live frequency, temperature, and mini-charts right in your top panel.

---

## 📦 Installation / Установка

### Ubuntu / Debian / Linux Mint / Pop!_OS (`.deb`)
```bash
sudo apt install ./auto-cpufreq-mod-VanSerhii_3.2.0-11_amd64.deb
```

### Fedora / RHEL / AlmaLinux / Rocky Linux (`.rpm`)
```bash
sudo dnf install ./auto-cpufreq-mod-VanSerhii-3.2.0-11-1.x86_64.rpm
```

### Universal Linux Installer (Arch, Manjaro, openSUSE, EndeavourOS, etc.)
```bash
tar -xzf auto-cpufreq-mod-VanSerhii_3.2.0-11_universal.tar.gz
cd auto-cpufreq-mod-VanSerhii-3.2.0-11
sudo ./install.sh
```

---

## 🙏 Credits
Original core engine and CLI/GUI foundation by [Adnan Hodzic](https://github.com) (LGPL-3.0).

## 📸 Screenshots / Скриншоты
![Main Dashboard](1.png)
![UI Skins & HiDPI](2.png)
![Power Monitor](3.png)
![Languages & GNOME Widget](4.png)
