<div align="center">

<img src="docs/hero-ru.webp" alt="Окно программы: процессор и батарея">

Программа для Ubuntu: переключает режимы процессора Intel и AMD, показывает датчики и следит за перегревом.

[Скачать](https://github.com/VanSerhii/auto-cpufreq-mod/releases/latest) · [Видео на YouTube](https://www.youtube.com/@VanSerhii) · [English](#english)

<a href="https://youtu.be/eij40y3JfIY"><img src="docs/youtube-ru.webp" alt="Видео: auto-cpufreq mod за 2 минуты" width="560"></a>

</div>

## Установка

Нужна Ubuntu 26.04 или новее. Скачайте файл `.deb` со [страницы выпуска](https://github.com/VanSerhii/auto-cpufreq-mod/releases/latest) и в папке с ним выполните:

```bash
sudo apt install ./auto-cpufreq-mod_*_all.deb
```

Виджет в верхней панели и плитка «Процессор» в быстрых настройках появятся после выхода из системы и входа.

Чтобы новые версии приходили вместе с обновлениями Ubuntu, включите в программе «О программе» → «Обновления» → «Вместе с обновлениями Ubuntu».

## Датчики

![Раздел «Датчики»: карта компьютера и шкалы показаний](docs/sensors-ru.webp)

Страница «Питание» → «Датчики». На карте все части компьютера, у которых есть датчики, и все встроенные диски: NVMe, SSD и жёсткие. Нажмите на часть, чтобы видеть только её показания. Светлая полоса на шкале показывает наименьшее и наибольшее значение с открытия окна.

Многие датчики настольных плат, обороты на части Dell и HP и температуру дисков SATA Ubuntu сама не включает. Кнопка «Найти все датчики» пробует подходящие драйверы Linux по одному. Если компьютер при этом завис, перезагрузите его: программа записывает каждый драйвер до запуска, узнаёт виновника и больше его не загружает. «Отменить» сразу убирает всё, что добавил поиск.

## Режимы

Переключаются в окне программы на странице «Обзор», а также в виджете.

![Переключатель режимов: автоматический, экономия, баланс, производительность](docs/modes-ru.webp)

| Режим | Что делает |
| --- | --- |
| Автоматический | Выбирает режим по питанию (сеть или батарея), запущенной программе или расписанию |
| Экономия | Без турбо, меньше нагрев и расход |
| Баланс | Турбо при нагрузке |
| Производительность | Наибольшая частота |

### Режим питания в настройках Ubuntu

Режимы в настройках Ubuntu (страница «Питание») управляют этой же программой. Что выбрано в одном месте, видно и в другом.

![Настройки Ubuntu и виджет показывают один и тот же режим](docs/desktop-ru.webp)

Автоматического режима в Ubuntu нет. Чтобы вернуться к нему, выберите «Автоматический» в программе или в виджете.

### Экономия при низком заряде

При заряде 20 % и ниже включается «Экономия», какой бы режим ни был выбран. Порог можно изменить от 5 до 50 % или выключить на странице «Автоматизация». Если после этого выбрать другой режим, он останется.

![Настройка порога заряда](docs/low-ru.webp)

## Кто управляет скоростью

На странице «Управление» выбирается, кто решает, когда включать турбо: сам процессор или программа.

![Страница «Управление»: процессор решает сам или программа следит за турбо](docs/control-ru.webp)

| | Процессор решает сам | Программа следит за турбо |
| --- | --- | --- |
| Как работает | Скорость выбирают процессор и ядро Linux, программа задаёт режим и ограничения | Программа каждые две секунды смотрит на загрузку и температуру и включает или выключает турбо |
| Откуда | Стандартный способ Ubuntu, включён сразу | Идея auto-cpufreq Аднана Ходжича |
| Плюсы | Реагирует за тысячные доли секунды | Нет турбо без настоящей работы, пауза до перегрева |
| Минусы | Включает турбо даже для мелочей | Турбо запаздывает до двух секунд |
| Кому подходит | Большинству компьютеров, особенно новым | Может помочь старым ноутбукам |

Кнопка «Сравнить на этом компьютере» даёт обоим способам одинаковую работу и измеряет скорость, мощность и нагрев. Это занимает две минуты.

## Профили

Настройки можно сохранить в файл, перенести на другой компьютер или отправить другим. Раздел «Профили» находится на странице «Автоматизация».

![Список профилей](docs/profiles-ru.webp)

Перед включением профиля программа показывает, как сейчас и как будет, и объясняет каждую настройку.

![Сравнение: сейчас и с профилем](docs/compare-ru.webp)

- Чужой профиль включается только после подтверждения, что ответственность берёте вы. Если его файл потом изменится, программа спросит снова.
- То, чего на этом компьютере нет, пропускается, и программа называет причину.
- Разгон, снижение напряжения и фиксированная частота в профиль не попадают.
- Прежние настройки можно вернуть кнопкой.
- Файл `.acfm` текстовый, с пояснениями на английском.
- Подходят и профили оригинальной программы: файл `auto-cpufreq.conf` из [auto-cpufreq](https://github.com/AdnanHodzic/auto-cpufreq) Аднана Ходжича. Частоты в кГц программа пересчитывает для вашего процессора.

В терминале:

```bash
auto-cpufreq-mod --export мой.acfm         # сохранить настройки
auto-cpufreq-mod --show чужой.acfm         # только показать, что изменится
sudo auto-cpufreq-mod --import чужой.acfm  # включить после подтверждения
```

## Возможности

- Частота, температура, мощность и загрузка каждого ядра. Если датчика нет, показания нет.
- Термозащита: снижает частоту при перегреве, работает и при закрытом окне.
- Батарея: ячейки, износ, прогноз времени. Предел зарядки, если ноутбук его поддерживает.
- Расход энергии по программам.
- История за день, неделю и месяц.
- Вентилятор, и отдельно все датчики: карта компьютера и шкала для каждого показания.
- Предупреждения: перегрев, остановка вентилятора, быстрый расход батареи.
- Виджет GNOME: верхняя панель и плитка в быстрых настройках.
- Предел частоты, отдельно для батареи.
- Стресс-тест, отчёт, показания в CSV.
- Раздел «Профи»: фиксированная частота, разгон, снижение напряжения.
- 11 языков, 5 палитр, светлая и тёмная темы, справка (F1).

### Процессор

![Процессор](docs/processor.webp)

### Батарея

![Батарея](docs/battery.webp)

### Расход по программам

![Программы](docs/programs.webp)

### Вентилятор

![Вентилятор](docs/fan.webp)

Если ноутбук не сообщает обороты Linux, программа ищет их в контроллере по таблицам BIOS. Это работает на части моделей HP и Lenovo IdeaPad / Legion и на некоторых ASUS, Toshiba, Gigabyte и Sony. Для 439 названий моделей известен только процент от полной скорости. В контроллер программа ничего не записывает.

На Dell, которые это позволяют, есть «Вентилятор на полную скорость». После выключения вентилятором снова управляет сам компьютер.

### История

![История](docs/history.webp)

### Виджет GNOME

![Виджет в верхней панели и плитка «Процессор» в быстрых настройках](docs/widget.webp)

- **Верхняя панель** (слева): показания, графики и режимы.
- **Быстрые настройки** (справа): плитка «Процессор». Нажатие на неё переключает между автоматическим режимом и последним выбранным, стрелка открывает список режимов.

### Настройки

![Окно настроек: темы слева, картинка и настройки справа](docs/settings-ru.webp)

Открываются шестерёнкой в заголовке окна. Есть поиск по всем настройкам.

### Автоматизация и «Профи»

<details>
<summary>Показать</summary>

![Автоматизация](docs/automation.webp)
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

- В быстрых настройках GNOME вместо плитки «Питание» появляется плитка «Процессор»: в ней те же режимы и ещё автоматический.
- Службы `power-profiles-daemon` и `tuned` отключаются: они управляют теми же настройками, и две программы мешали бы друг другу. На запросы Ubuntu и других программ о режиме питания отвечает auto-cpufreq mod.
- Старая версия 3.2 заменяется.
- Источник обновлений добавляется, только если вы включили его в программе. При удалении программы он тоже удаляется.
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

[Download](https://github.com/VanSerhii/auto-cpufreq-mod/releases/latest) · [Videos on YouTube](https://www.youtube.com/@VanSerhii)

<a href="https://youtu.be/LS3a5H6kP-k"><img src="docs/youtube-en.webp" alt="Video: auto-cpufreq mod in 2 minutes" width="560"></a>

</div>

## Install

Ubuntu 26.04 or newer is needed. Download the `.deb` file from the [release page](https://github.com/VanSerhii/auto-cpufreq-mod/releases/latest), and in its folder run:

```bash
sudo apt install ./auto-cpufreq-mod_*_all.deb
```

The widget in the top bar and the “Processor” tile in the quick settings appear after you log out and in.

To get new versions together with the updates of Ubuntu, switch on About → Updates → Together with the updates of Ubuntu.

## Sensors

![The Sensors section: a map of the computer and a scale for each reading](docs/sensors-en.webp)

Power → Sensors. The map has all parts of the computer with a sensor, and all built-in disks: NVMe, SSD and hard disks. Press a part to see only its readings. The light band on a scale shows the lowest and highest value since the window was opened.

“Find all sensors” tries the kernel drivers that Ubuntu does not load by itself: for the chips of desktop boards, for Dell (`dell_smm_hwmon` with `ignore_dmi`), for HP and for SATA disks. Each name is written to the disk before its driver starts; if the computer freezes, that driver is left out after the restart. “Undo” unloads what was added.

## Modes

Switched in the window on the Overview page, and in the widget. Automatic chooses by power source, running program or schedule.

![The mode switch: Automatic, Power Saver, Balanced, Performance](docs/modes-en.webp)

### The power mode in the settings of Ubuntu

The modes in the settings of Ubuntu (page Power) control this same program. What you choose in one place shows in the other.

![The settings of Ubuntu and the widget show the same mode](docs/desktop-en.webp)

Ubuntu has no automatic mode. To return to it, choose Automatic in the program or in the widget.

### Power Saver at a low battery

At a charge of 20 % or less Power Saver goes on, whichever mode is set. The Automation page changes the limit, from 5 to 50 %, or switches this off. A mode that you choose after that stays.

![The limit of the charge](docs/low-en.webp)

## Who controls the speed

The Control page chooses who decides when turbo goes on.

![The Control page](docs/control-en.webp)

- **The processor decides itself:** the standard way of Ubuntu and the default. It reacts within thousandths of a second, but uses turbo even for tiny tasks. Best for most computers.
- **The program watches turbo:** the idea of auto-cpufreq by Adnan Hodzic. Every two seconds the program looks at load and temperature and switches turbo on or off. Cooler at rest, but turbo comes up to two seconds late. Can help older laptops.

“Compare on this computer” gives both the same work and measures speed, power and heat. It takes two minutes.

## Profiles

Save the settings to a file, use them on another computer, or share them. The section is on the Automation page.

![The list of profiles](docs/profiles-en.webp)

Before a profile is used, the program shows how it is now and how it will be, and explains each setting.

![Comparison: now and with the profile](docs/compare-en.webp)

- A profile of someone else is used only after you confirm that you take the responsibility. If its file changes later, you are asked again.
- What this computer does not have is skipped, with the reason.
- Overclocking, undervolting and fixed frequencies are never part of a profile.
- One button brings the settings before back.
- The `.acfm` file is plain text with comments.
- Profiles of the original program work, too: the file `auto-cpufreq.conf` of [auto-cpufreq](https://github.com/AdnanHodzic/auto-cpufreq) by Adnan Hodzic. Frequencies in kHz are recalculated for your processor.

```bash
auto-cpufreq-mod --export mine.acfm          # save the settings
auto-cpufreq-mod --show theirs.acfm          # only show what would change
sudo auto-cpufreq-mod --import theirs.acfm   # use it, after your consent
```

## Features

- Frequency, temperature, power and load of each core. No sensor, no reading.
- Thermal guard: lowers the frequency when too hot, also while the window is closed.
- Battery: cells, wear, time left. A charge limit if the laptop supports one.
- Energy use by program.
- History of a day, a week and a month.
- Fan and all sensors. On some laptops the fan speed is read from the controller; for 439 model names only as a percentage. Nothing is written to the controller.
- Fan at full speed, on Dell computers that allow it. Switched off, the computer controls the fan again.
- Warnings: overheating, a stopped fan, fast battery drain.
- GNOME widget: readings, charts and modes in the top bar, and a “Processor” tile with the modes in the quick settings.
- A frequency limit, with its own value on battery.
- Stress test, report, CSV.
- Expert section: fixed frequency, overclocking, undervolting. These can make the computer unstable; use the BIOS instead if it has such settings.
- 11 languages, 5 palettes, light and dark, help (F1).

Tested on real computers: HP Laptop 15-dw2xxx (Core i3-1005G1), Dell OptiPlex 3050 (Core i5-7500T), Gigabyte H77M-D3H (Core i5-3450). Tested only on simulated computers: AMD, turbo overclocking, undervolting, the fans of other laptops.

In the quick settings of GNOME the “Processor” tile takes the place of “Power Mode”: the same modes, and Automatic. The package switches off `power-profiles-daemon` and `tuned`, which control the same settings, and answers in their place when Ubuntu or a program asks for a power mode. Removing it brings them back.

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

A new version: raise it in `acfm/__init__.py`, the metainfo file and `debian/changelog` (as `1:1.3`, the `1:` stays), and write `docs/release-notes.md`. Then press Actions → Build → Run workflow. GitHub builds the package, tests it and publishes the release, and the program finds it as an update. The release is also a source for apt, signed with the key in the secret `APT_KEY`; `tools/release-key.sh` makes that key once.

</details>

Если программа пригодилась, поставьте звезду или [напишите, чего не хватает](https://github.com/VanSerhii/auto-cpufreq-mod/issues).

If you find the program useful, star the repository or [tell me what is missing](https://github.com/VanSerhii/auto-cpufreq-mod/issues).

## Лицензия · License

GPL-3.0-or-later. Программа написана с нуля, идея взята из [auto-cpufreq](https://github.com/AdnanHodzic/auto-cpufreq) Аднана Ходжича. · Written from scratch, inspired by [auto-cpufreq](https://github.com/AdnanHodzic/auto-cpufreq) by Adnan Hodzic.

`acfm/hw/boards.py` is made from [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (MPL-2.0), `acfm/hw/laptops.py` from [NBFC-Linux](https://github.com/nbfc-linux/nbfc-linux) (GPL-3.0). The rules for laptop fans were checked with tables from [linuxhw/ACPI](https://github.com/linuxhw/ACPI).
