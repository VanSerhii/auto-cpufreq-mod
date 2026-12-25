![Профили](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.1/docs/profiles-ru.webp)

English below.

## Профили

Настройки программы теперь можно сохранить в файл, перенести на другой компьютер и отправить другим.

## Подходят профили из auto-cpufreq

**Файлы настроек оригинальной программы [auto-cpufreq](https://github.com/AdnanHodzic/auto-cpufreq) Аднана Ходжича работают и здесь.** Откройте свой `auto-cpufreq.conf`: «Автоматизация» → «Профили» → «Открыть файл».

- **Переносятся:** режимы для сети и батареи, турбо, предел зарядки, режим охлаждения производителя, если он одинаковый для сети и батареи.
- **Не переносятся:** частоты в кГц, они подходят только одному процессору, и настройки, которых здесь нет. Программа перечислит их перед включением.

## Как сейчас и как будет

Перед включением видно каждое изменение: рисунок «было → станет» и объяснение. Прежние настройки возвращаются одной кнопкой.

![Сравнение](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.1/docs/compare-ru.webp)

## Чужие профили

- Включаются только после подтверждения, что ответственность берёте вы.
- Разгон, снижение напряжения и фиксированная частота в профиль не попадают.
- Чего нет на вашем компьютере, то пропускается.

## Ещё

- Готовые профили: «Тихо», «Игры», «В дороге»
- Раздел «Профили» в справке
- Команды терминала: `--show`, `--export`, `--import`

## Установка

Ubuntu 26.04 или новее. Скачайте файл `.deb` ниже и выполните в папке с ним:

```
sudo apt install ./auto-cpufreq-mod_1.1_all.deb
```

---

# English

![Profiles](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.1/docs/profiles-en.webp)

## Profiles

The settings can now be saved to a file, used on another computer and shared.

## Profiles of auto-cpufreq work, too

**Configuration files of the original program [auto-cpufreq](https://github.com/AdnanHodzic/auto-cpufreq) by Adnan Hodzic can be used here.** Open your `auto-cpufreq.conf`: Automation → Profiles → Open a file.

- **Taken over:** the modes for mains and battery, turbo, the charge limit, and the maker's cooling mode if it is the same for mains and battery.
- **Left out:** frequencies in kHz, which belong to one processor, and settings that do not exist here. The program lists them before you use the profile.

## Now and then

Before a profile is used you see each change as a picture with an explanation. One button brings the settings before back.

![Comparison](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.1/docs/compare-en.webp)

## Profiles of others

- They are used only after you confirm that you take the responsibility.
- Overclocking, undervolting and fixed frequencies are never part of a profile.
- What your computer does not have is skipped.

## Also

- Ready-made profiles: Quiet, Games, On the road
- A section about profiles in the help
- Terminal commands: `--show`, `--export`, `--import`

## Install

Ubuntu 26.04 or newer. Download the `.deb` file below, and in its folder run:

```
sudo apt install ./auto-cpufreq-mod_1.1_all.deb
```
