## 🚀 Release v3.2.0-11

### Что нового (RU)
* **Карточка процессора с логотипом бренда:** автоопределение Intel / AMD / ARM, паспортного теплопакета (**TDP**), предельной температуры (**TjMax**) и **Мин / Макс температуры за сессию**.
* **Обновлённая телеметрия в реальном времени:** 3 отдельные сглаженные векторные дорожки (**Частота GHz**, **Температура °C**, **Мощность W**) на всю ширину с интерактивным курсором при наведении мыши.
* **Логичная компоновка «Информация о системе»:** строгое разделение на аппаратную часть слева (**Устройство, Процессор, Ядра, Архитектура, GPU, ОЗУ**) и программную среду справа (**Дистрибутив, Ядро, Окружение, Драйвер ЦП, Аптайм**).
* **Автомасштабирование интерфейса (HiDPI):** автоматическая адаптация шрифтов, отступов, графиков и окон под Full HD, 2K и 4K мониторы + выбор масштаба в меню `☰`.
* **Улучшения интерфейса и совместимости:** автозапуск в развёрнутом окне, исправленная подсветка меню без системных синих артефактов во всех 10 скинах, многоязычные метаданные AppStream для Центров приложений (`.deb` и `.rpm`), а также повышенная отказоустойчивость на ноутбуках HP, Lenovo, ASUS, Acer, Dell, MSI и стационарных ПК без батареи.

### What's New (EN)
* **Vendor CPU Specs Panel:** Auto-detection of Intel / AMD / ARM badge, **TDP**, **TjMax**, and live session **Min/Max temperature**.
* **3-Lane Smooth Cairo Live Telemetry:** Full-width anti-aliased graphs for **Frequency (GHz)**, **Temperature (°C)**, and **Power (W)** with hover crosshair tooltips.
* **Logical System Info Split:** Hardware specs on the left (**Device, CPU, Cores, Arch, GPU, RAM**) and Software environment on the right (**Distro, Kernel, Desktop, CPU Driver, Uptime**).
* **HiDPI Auto-Scaling & Maximized Startup:** Automatic UI/DPI scaling for Full HD, 2K, and 4K displays with manual scale selector in `☰`.
* **Cross-Distro & Hardware Resilience:** Added native Fedora `.rpm` package, localized AppStream metadata for Software Centers, and hardened hardware sensor fallbacks across major laptop and desktop brands.
