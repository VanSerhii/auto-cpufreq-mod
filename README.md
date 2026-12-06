<div align="center">

<img src="logo.png" width="96" alt="auto-cpufreq mod logo" />

# ⚡ auto-cpufreq mod by VanSerhii

**Advanced GTK3 GUI, Real-Time 3-Lane Cairo Telemetry, Smart Guard & GNOME Shell Widget for Linux Laptops & Desktops**

`🚀 Release v3.2.0-11` · `🐧 Ubuntu | Debian | Fedora | Arch` · `🎨 10 UI Skins` · `🌍 11 Languages` · `⚖️ GPLv3`

*Built on top of the legendary [AdnanHodzic/auto-cpufreq](https://github.com) core engine.*

[🇷🇺 Русский](#-описание-ru) • [🇬🇧 English](#-overview-en) • [📊 Сравнение](#-comparison--сравнение-с-базовой-версией) • [📸 Скриншоты](#-screenshots--скриншоты) • [📦 Установка](#-installation--установка)

</div>

---

## 🇷🇺 Описание (RU)

**auto-cpufreq mod by VanSerhii** — это глубоко переработанная графическая оболочка и интеллектуальный контроллер энергопотребления для ноутбуков и настольных ПК под управлением Linux (Intel, AMD Ryzen и ARM). Программа автоматически балансирует максимальную автономность от батареи и пиковую производительность от сети, предоставляя полный визуальный контроль над частотами, температурами, напряжением и мощностью в реальном времени.

### Ключевые возможности
* **📈 3-дорожечная сглаженная телеметрия Cairo:** независимые векторные графики реального времени для **Частоты ЦП (GHz)**, **Температуры (°C)** и **Потребления пакета (W)** с интерактивным видоискателем при наведении курсора.
* **🏷️ Карточка процессора с логотипом бренда:** автоматическое определение **Intel / AMD / ARM**, паспортного теплопакета (**TDP**), предельной температуры (**TjMax**) и **Мин / Макс температуры за сессию**.
* **🛡️ Smart Guard (Умная защита):** автоматическая термозащита при достижении порога (`85 °C`), автопереключение профилей при подключении/отключении зарядного устройства и игровой буст под нагрузкой.
* **⚡ Монитор питания и напряжений:** отдельное окно с графиками напряжения ядра (`V`), мощности (`W`), скорости разряда батареи и экспортом пиковых значений в **CSV**.
* **🖥️ Логичная компоновка «Информация о системе»:** чёткое разделение на **Аппаратную часть** (Устройство, Процессор, Ядра, Архитектура, GPU, ОЗУ) и **Программную среду** (Дистрибутив, Ядро Linux, Окружение Wayland/X11, Драйвер ЦП, Аптайм).
* **🎨 10 встроенных скинов и 11 языков:** мгновенное переключение тем оформления (*Аврора Pro, Карбон, Рубин, Сапфир, Неон, Киберпанк, Матрица, Fallout Pip-Boy, Модерн, Стандарт*) и локализация на 11 языков без перезапуска.
* **🔍 Автомасштабирование HiDPI и виджет GNOME Shell:** автоматическая адаптация под экраны Full HD, 2K и 4K, а также живой индикатор частоты, температуры и мини-графиков в верхней панели GNOME.
* **🧪 Экспериментальные возможности (Experimental Lab):** расширенные инструменты тонкой настройки для опытных пользователей — ручное ограничение диапазона частот ЦП (Intel/AMD), принудительное управление Turbo Boost, расширенные параметры планировщика и живой редактор конфигурации.

---

## 🇬🇧 Overview (EN)

**auto-cpufreq mod by VanSerhii** is a heavily enhanced graphical interface and power/frequency controller for Linux laptops and desktops (Intel, AMD Ryzen, and ARM). It dynamically balances battery longevity and peak AC performance while giving you real-time visibility into per-core clocks, thermals, core voltage, and package wattage.

### Key Highlights
* **📈 3-Lane Smooth Cairo Live Telemetry:** Dedicated anti-aliased real-time graphs for **CPU Frequency (GHz)**, **Temperature (°C)**, and **Package Power (W)** with hover crosshair inspection.
* **🏷️ Vendor CPU Specs Badge:** Auto-detects **Intel / AMD / ARM** processors with authentic brand logo, **TDP**, **TjMax**, and live session **Min/Max temperatures**.
* **🛡️ Smart Guard:** Thermal throttling protection (`85 °C`), automatic AC / Battery profile switching, and heavy-load Game Boost.
* **⚡ Dedicated Power & Voltage Monitor:** Real-time Core Voltage (`V`), Package Wattage (`W`), battery discharge metrics, and **CSV** peak logging.
* **🖥️ Logical Hardware / Software System Info:** Clean split view of **Hardware** (Device, CPU, Cores, Arch, GPU, RAM) and **Software** (Distro, Kernel, Desktop/Wayland, CPU Driver, Uptime).
* **🎨 10 UI Skins & 11 Languages:** Live theme switching (*Aurora Pro, Carbon, Ruby, Sapphire, Neon, Cyberpunk, Matrix, Fallout Pip-Boy, Modern, Standard*) and instant switching between 11 languages.
* **🔍 HiDPI Auto-Scaling & GNOME Top Bar Widget:** Automatic DPI scaling for 1080p, 2K, and 4K displays plus a live GNOME Shell top bar monitor.
* **🧪 Experimental Features (Experimental Lab):** Advanced tuning tools for power users — manual CPU min/max frequency clamping (Intel & AMD), direct Turbo Boost override, deep power-saving tweaks, and built-in config editor.

---

## 📊 Comparison / Сравнение с базовой версией

| Feature / Функция | Original `auto-cpufreq` | `auto-cpufreq mod by VanSerhii` |
| :--- | :---: | :---: |
| Automatic CPU Governor & Turbo Control | ✅ | ✅ |
| Real-Time 3-Lane Cairo Graphs (GHz / °C / W) | ❌ | ✅ |
| Vendor CPU Logo + TDP, TjMax & Session Min/Max | ❌ | ✅ |
| Dedicated Power & Voltage Monitor + CSV Export | ❌ | ✅ |
| Smart Guard (Thermal Limit + AC/Bat Auto-Switch) | ❌ | ✅ |
| 10 Built-in UI Skins & HiDPI Auto-Scaling | ❌ | ✅ |
| 11 Interface Languages | ❌ | ✅ |
| GNOME Shell Top Bar Live Widget & Mini-Charts | ❌ | ✅ |
| Native `.deb`, `.rpm` & Universal Tarball Packages | ❌ | ✅ |

---

## 📸 Screenshots / Скриншоты

| Main Dashboard & 3-Lane Telemetry | 10 Built-in UI Skins & HiDPI |
| :---: | :---: |
| ![Main Dashboard](screenshot-dashboard.png) | ![UI Skins](screenshot-skins.png) |
| **Power & Voltage Monitor** | **Multi-Language & System Info** |
| ![Power Monitor](screenshot-power-monitor.png) | ![System Info](screenshot-system-info.png) |

<div align="center">

**GNOME Shell Top Bar & Quick Settings Live Widget**

<a href="screenshot-gnome-widget.png"><img src="screenshot-gnome-widget.png" height="185" alt="GNOME Shell Top Bar Widget" /></a>

</div>

---

## 📦 Installation / Установка

Download the latest release package for your distribution from the [**Releases**](https://github.com) page:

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

## 🗑️ Uninstall / Удаление

* **Ubuntu / Debian:** `sudo apt remove auto-cpufreq-mod-vanserhii`
* **Fedora / RHEL:** `sudo dnf remove auto-cpufreq-mod-VanSerhii`
* **Universal (TAR.GZ):** `sudo /opt/auto-cpufreq/current/venv/bin/auto-cpufreq --remove`

---

## 🙏 Credits & License

* Original core engine and CLI/GUI foundation by [**Adnan Hodzic**](https://github.com).
* UI overhaul, telemetry engine, Smart Guard, skins, packaging & localization by [**VanSerhii**](https://github.com).
* Distributed under the **GNU General Public License v3.0 / LGPL-3.0**.
