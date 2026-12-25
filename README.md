<div align="center">

<img src="docs/hero-ru.webp" alt="Окно программы: процессор и батарея">

Программа для Ubuntu: переключает режимы процессора Intel и AMD, показывает датчики и следит за перегревом.

[Скачать](https://github.com/VanSerhii/auto-cpufreq-mod/releases/latest) · [English](#english)

</div>

## Установка

Нужна Ubuntu 26.04 или новее.

```bash
wget https://github.com/VanSerhii/auto-cpufreq-mod/releases/download/v1.0/auto-cpufreq-mod_1.0_all.deb
sudo apt install ./auto-cpufreq-mod_1.0_all.deb
```

Виджет в верхней панели и плитка «Процессор» в быстрых настройках появятся после выхода из системы и входа.

## Режимы

| Режим | Что делает |
| --- | --- |
| Автоматический | Выбирает режим по питанию (сеть или батарея), запущенной программе или расписанию |
| Экономия | Без турбо, меньше нагрев и расход |
| Баланс | Турбо при нагрузке |
| Производительность | Наибольшая частота |

## Возможности

- Частота, температура, мощность и загрузка каждого ядра. Если датчика нет, показания нет.
- Термозащита: снижает частоту при перегреве, работает и при закрытом окне.
- Батарея: ячейки, износ, прогноз времени. Предел зарядки, если ноутбук его поддерживает.
- Расход энергии по программам.
- История за день, неделю и месяц.
- Вентилятор и все датчики компьютера.
- Предупреждения: перегрев, остановка вентилятора, быстрый расход батареи.
- Виджет GNOME: верхняя панель и плитка в быстрых настройках.
- Стресс-тест, отчёт, показания в CSV.
- Раздел «Профи»: фиксированная частота, разгон, снижение напряжения.
- 11 языков, 5 палитр, светлая и тёмная темы, справка (F1).

### Процессор

![Процессор](docs/processor.webp)

### Батарея

![Батарея](docs/battery.webp)

### Расход по программам

![Программы](docs/programs.webp)

### Вентилятор и датчики

![Вентилятор](docs/fan.webp)

Если ноутбук не сообщает обороты Linux, программа ищет их в контроллере по таблицам BIOS. Это работает на части моделей HP и Lenovo IdeaPad / Legion и на некоторых ASUS, Toshiba, Gigabyte и Sony. Для 439 названий моделей известен только процент от полной скорости. В контроллер программа ничего не записывает.

### История

![История](docs/history.webp)

### Виджет GNOME

![Виджет в верхней панели и плитка «Процессор» в быстрых настройках](docs/widget.webp)

- **Верхняя панель** (слева): показания, графики и режимы.
- **Быстрые настройки** (справа): плитка «Процессор». Нажатие на неё переключает между автоматическим режимом и последним выбранным, стрелка открывает список режимов.

### Автоматизация, управление, «Профи»

<details>
<summary>Показать</summary>

![Автоматизация](docs/automation.webp)
![Управление](docs/control.webp)
![Профи](docs/expert.webp)

Разгон и снижение напряжения могут привести к сбоям. Раздел открывается после согласия с рисками. Если такие настройки есть в BIOS, лучше менять их там.

</details>

## Какие компьютеры подходят

Процессоры Intel и AMD, с которыми работает Ubuntu 26.04. Списка моделей нет: возможности процессора программа узнаёт у ядра Linux.

| Проверено на настоящих компьютерах | Проверено только в тестах, на смоделированных компьютерах |
| --- | --- |
| HP Laptop 15-dw2xxx, Core i3-1005G1 | Процессоры AMD |
| Dell OptiPlex 3050, Core i5-7500T | Разгон турбо и снижение напряжения |
| Gigabyte H77M-D3H, Core i5-3450 | Вентиляторы других ноутбуков |

Об ошибке можно сообщить из меню программы: «Сообщить о проблеме».

<details>
<summary><b>Что меняется в системе при установке</b></summary>

- В быстрых настройках GNOME вместо переключателя «Режим питания» появляется плитка «Процессор»: в ней те же режимы и ещё автоматический.
- Службы `power-profiles-daemon` и `tuned` отключаются: они управляют теми же настройками, и две программы мешали бы друг другу.
- Старая версия 3.2 заменяется.
- `sudo apt remove auto-cpufreq-mod` удаляет программу и включает эти службы обратно.

</details>

<details>
<summary><b>Драйверы процессора</b></summary>

| Драйвер ядра | Процессоры | Чем управляет |
| --- | --- | --- |
| `intel_pstate` | Intel Core с HWP, в том числе с P- и E-ядрами | EPP, турбо, предел частоты |
| `intel_pstate` без HWP, `intel_cpufreq` | Более старые Intel Core | EPB, регулятор частоты, турбо, предел |
| `amd-pstate-epp` | AMD Zen с CPPC | EPP, турбо, предел частоты |
| `amd-pstate` | AMD Zen с CPPC в режимах passive и guided | Регулятор частоты, турбо, предел |
| `acpi-cpufreq` | Остальные AMD и старые Intel | Регулятор частоты, турбо, предел |

</details>

На картинках показан демонстрационный компьютер.

---

<div align="center">

<a id="english"></a>

<img src="docs/hero-en.webp" alt="The window: processor and battery">

A program for Ubuntu that switches the modes of Intel and AMD processors, shows the sensors and guards against overheating.

[Download](https://github.com/VanSerhii/auto-cpufreq-mod/releases/latest)

</div>

## Install

Ubuntu 26.04 or newer is needed.

```bash
wget https://github.com/VanSerhii/auto-cpufreq-mod/releases/download/v1.0/auto-cpufreq-mod_1.0_all.deb
sudo apt install ./auto-cpufreq-mod_1.0_all.deb
```

The widget in the top bar and the “Processor” tile in the quick settings appear after you log out and in.

## Features

- Modes: Automatic (by power source, running program or schedule), Power Saver, Balanced, Performance.
- Frequency, temperature, power and load of each core. No sensor, no reading.
- Thermal guard: lowers the frequency when too hot, also while the window is closed.
- Battery: cells, wear, time left. A charge limit if the laptop supports one.
- Energy use by program.
- History of a day, a week and a month.
- Fan and all sensors. On some laptops the fan speed is read from the controller; for 439 model names only as a percentage. Nothing is written to the controller.
- Warnings: overheating, a stopped fan, fast battery drain.
- GNOME widget: readings, charts and modes in the top bar, and a “Processor” tile with the modes in the quick settings.
- Stress test, report, CSV.
- Expert section: fixed frequency, overclocking, undervolting. These can make the computer unstable; use the BIOS instead if it has such settings.
- 11 languages, 5 palettes, light and dark, help (F1).

Tested on real computers: HP Laptop 15-dw2xxx (Core i3-1005G1), Dell OptiPlex 3050 (Core i5-7500T), Gigabyte H77M-D3H (Core i5-3450). Tested only on simulated computers: AMD, turbo overclocking, undervolting, the fans of other laptops.

In the quick settings of GNOME the “Processor” tile takes the place of “Power Mode”: the same modes, and Automatic. The package switches off `power-profiles-daemon` and `tuned`, which control the same settings. Removing it brings them back.

---

<details>
<summary><b>Для разработчиков · For developers</b></summary>

```bash
make check                                             # tests
sudo apt build-dep . && dpkg-buildpackage -us -uc -b   # package
```

| Folder | Content |
| --- | --- |
| `acfm/hw` | Detection, frequency control, sensors |
| `acfm/core` | Settings, thermal guard, the one place that decides the profile |
| `acfm/daemon.py` | System service: D-Bus and polkit |
| `acfm/ui` | GTK 4 and libadwaita window |
| `extension` | GNOME widget |
| `tools` | Imports the tables of boards and laptops |
| `tests/machines.py` | Simulated Intel and AMD computers |

A new version: raise it in `acfm/__init__.py`, the metainfo file and `debian/changelog` (as `1:1.1`, the `1:` stays), and write `docs/release-notes.md`. Then press Actions → Build → Run workflow. GitHub builds the package, tests it and publishes the release, and the program finds it as an update.

</details>

## Лицензия · License

GPL-3.0-or-later. Программа написана с нуля, идея взята из [auto-cpufreq](https://github.com/AdnanHodzic/auto-cpufreq) Аднана Ходжича. · Written from scratch, inspired by [auto-cpufreq](https://github.com/AdnanHodzic/auto-cpufreq) by Adnan Hodzic.

`acfm/hw/boards.py` is made from [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (MPL-2.0), `acfm/hw/laptops.py` from [NBFC-Linux](https://github.com/nbfc-linux/nbfc-linux) (GPL-3.0). The rules for laptop fans were checked with tables from [linuxhw/ACPI](https://github.com/linuxhw/ACPI).
