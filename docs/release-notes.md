![Что нового](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.3/docs/new-1.3-ru.webp)

English below.

## Раздел «Датчики»

![Раздел «Датчики»](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.3/docs/sensors-ru.webp)

Страница «Питание» → «Датчики». В центре карты процессор, вокруг остальные части компьютера. Чем часть горячее, тем теплее и быстрее свет, который от неё бежит. Нажмите на часть, и останутся только её показания.

- У каждого показания своя шкала. Светлая полоса показывает наименьшее и наибольшее значение с открытия окна
- Каждый диск нарисован таким, какой он есть: NVMe, SSD или жёсткий, с объёмом и моделью. Диск без датчика тоже виден
- У напряжений блока питания отмечена норма

## Поиск датчиков

Кнопка «Найти все датчики» пробует драйверы Linux, которые Ubuntu не загружает сама: для микросхем настольных плат, компьютеров Dell и HP и дисков SATA.

На некоторых компьютерах такой поиск может заморозить систему. Поэтому имя драйвера записывается на диск до его запуска. После перезагрузки программа знает, какой драйвер был виноват, и больше его не загружает. Кнопка «Отменить» сразу убирает всё, что добавил поиск.

## Вентилятор на Dell

Обороты теперь видны и на тех Dell, которых нет в списке драйвера Linux, например на OptiPlex 3050. Если модель позволяет, есть переключатель «Вентилятор на полную скорость». Когда он выключен или программа удалена, вентилятором управляет сам компьютер.

![Вентилятор](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.3/docs/fan.webp)

## Ещё

- Исправлено: батарея на рисунке могла быть закрашена целиком при любом заряде
- Температура процессора по данным BIOS подписана и стоит рядом с процессором
- Справка дополнена: «Датчики», поиск, вентилятор

Проверено на настоящих компьютерах: Dell OptiPlex 3050 и HP Laptop 15-dw2xxx. Поиск на платах других производителей и исключение драйвера после зависания проверены только в тестах.

## Установка

Ubuntu 26.04 или новее. Скачайте файл `.deb` ниже и выполните в папке с ним:

```
sudo apt install ./auto-cpufreq-mod_1.3_all.deb
```

Файлы `InRelease` и `Packages` нужны только для обновлений через Ubuntu.

---

# English

![What is new](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.3/docs/new-1.3-en.webp)

## The Sensors section

![The Sensors section](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.3/docs/sensors-en.webp)

Power → Sensors. The processor is in the middle of the map, and the other parts of the computer are around it. The hotter a part is, the warmer and faster is the light that runs from it. Press a part to see only its readings.

- Each reading has its own scale. The light band shows the lowest and highest value since the window was opened
- Each disk is drawn as what it is: NVMe, SSD or hard disk, with its size and model. A disk without a sensor is there, too
- The voltages of the power supply have their normal range marked

## Search for sensors

“Find all sensors” tries the Linux drivers that Ubuntu does not load by itself: for the chips of desktop boards, for Dell and HP computers and for SATA disks.

On some computers such a search can freeze the system. So the name of each driver is written to the disk before it starts. After a restart the program knows which driver it was and does not load it again. “Undo” takes away at once what the search has added.

## Fan on a Dell

The speed is now shown also on Dell computers that are not on the list of the Linux driver, such as the OptiPlex 3050. Models that allow it have a switch, “Fan at full speed”. When it is off or the program is removed, the computer controls the fan itself.

## Also

- Fixed: the battery in a picture could be filled completely at any charge
- The temperature of the processor as the BIOS measures it has its own label and stands with the processor
- More in the help: sensors, the search, the fan

Tested on real computers: Dell OptiPlex 3050 and HP Laptop 15-dw2xxx. The search on boards of other makers and leaving out a driver after a freeze are tested only in simulation.

## Install

Ubuntu 26.04 or newer. Download the `.deb` file below, and in its folder run:

```
sudo apt install ./auto-cpufreq-mod_1.3_all.deb
```

The files `InRelease` and `Packages` are only for updates through Ubuntu.
