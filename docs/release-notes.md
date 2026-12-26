![Что нового](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/4cc4baf65d3cd90e3511131061f0aaea89ab407a/docs/new-1.2-ru.webp)

English below.

![Настройки Ubuntu и виджет](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.2/docs/desktop-ru.webp)

## Режим питания в настройках Ubuntu

Режимы на странице «Питание» в настройках Ubuntu теперь управляют программой. Что выбрано в одном месте, видно и в другом. Программы, которые просят режим у Ubuntu, например игры, тоже получают ответ.

## Экономия при низком заряде

При заряде 20 % и ниже включается «Экономия». Порог меняется или выключается на странице «Автоматизация». Если после этого выбрать другой режим, он останется.

![Порог заряда](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.2/docs/low-ru.webp)

## Новые версии вместе с обновлениями Ubuntu

«Настройки» → «Обновления» → «Вместе с обновлениями Ubuntu». Переключатель выключен, пока вы его не включите. Каждый выпуск подписан, изменённый пакет Ubuntu не примет.

## Новое окно «Настройки»

Открывается шестерёнкой в заголовке. Слева темы и поиск, на каждой странице картинка сразу показывает, что вы меняете. «Процессор и батарея» показывает всё, что задано сейчас, и ведёт на нужную страницу.

![Настройки](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.2/docs/settings-ru.webp)

## Ещё

- Виджет и плитка «Процессор» показывают, что включена экономия из-за низкого заряда
- Справка: новые разделы «Режим питания в Ubuntu» и «Настройки», дополнены «Автоматизация» и «Обновления»

## Установка

Ubuntu 26.04 или новее. Скачайте файл `.deb` ниже и выполните в папке с ним:

```
sudo apt install ./auto-cpufreq-mod_1.2_all.deb
```

После установки выйдите из системы и войдите, чтобы обновился виджет. Файлы `InRelease` и `Packages` нужны только для обновлений через Ubuntu.

---

# English

![What is new](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/4cc4baf65d3cd90e3511131061f0aaea89ab407a/docs/new-1.2-en.webp)

![Ubuntu Settings and the widget](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.2/docs/desktop-en.webp)

## The power mode in the settings of Ubuntu

The modes on the Power page of the Ubuntu settings now control the program. What you choose in one place shows in the other. Programs that ask Ubuntu for a mode, such as games, get an answer, too.

## Power Saver at a low battery

At a charge of 20 % or less Power Saver goes on. Change the limit or switch it off on the Automation page. A mode that you choose after that stays.

![The limit of the charge](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.2/docs/low-en.webp)

## New versions together with the updates of Ubuntu

Preferences → Updates → Together with the updates of Ubuntu. It is off until you switch it on. Each release is signed, and Ubuntu refuses a changed package.

## New Preferences

The gear in the title bar opens them. Topics and a search are on the left, and on each page a picture shows at once what you change. “Processor and battery” lists all that is set now and leads to the right page.

![Preferences](https://raw.githubusercontent.com/VanSerhii/auto-cpufreq-mod/v1.2/docs/settings-en.webp)

## Also

- The widget and the Processor tile tell when a low battery has switched to Power Saver
- Help: new sections “Power mode in Ubuntu” and “Preferences”, more in Automation and Updates

## Install

Ubuntu 26.04 or newer. Download the `.deb` file below, and in its folder run:

```
sudo apt install ./auto-cpufreq-mod_1.2_all.deb
```

Log out and in after the installation, so that the widget is new, too. The files `InRelease` and `Packages` are only for updates through Ubuntu.
