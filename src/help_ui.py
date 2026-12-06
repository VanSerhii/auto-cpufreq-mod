import math
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, GdkPixbuf, GLib

def _get_skin_palette():
    try:
        sk = __import__("theme_ui").state.get("current", "Аврора Pro")
    except Exception:
        sk = "Аврора Pro"
    if "Fallout" in sk:
        return (7, 15, 9), (57, 255, 20), [(57, 255, 20), (255, 176, 0), (163, 230, 53)]
    if "Рубин" in sk or "Карбон" in sk:
        return (24, 14, 18), (239, 68, 68), [(248, 113, 113), (251, 146, 60), (244, 63, 94)]
    if "Матрица" in sk:
        return (8, 22, 17), (16, 185, 129), [(52, 211, 153), (16, 185, 129), (45, 212, 191)]
    if "Киберпанк" in sk:
        return (10, 12, 24), (255, 0, 85), [(0, 240, 255), (252, 238, 10), (255, 0, 85)]
    return (14, 22, 42), (56, 189, 248), [(56, 189, 248), (52, 211, 153), (251, 146, 60)]

def _make_banner_widget(mode):
    W, H = 560, 118
    bg, brd, cols = _get_skin_palette()
    buf = bytearray([bg[0], bg[1], bg[2]] * (W * H))

    def _px(x, y, r, g, b):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            buf[i] = r; buf[i+1] = g; buf[i+2] = b

    def _rect(x0, y0, rw, rh, col, fill=True):
        r, g, b = col
        for x in range(int(x0), int(x0 + rw)):
            _px(x, int(y0), r, g, b); _px(x, int(y0 + rh - 1), r, g, b)
        for y in range(int(y0), int(y0 + rh)):
            _px(int(x0), y, r, g, b); _px(int(x0 + rw - 1), y, r, g, b)
        if fill:
            fr, fg, fb = max(bg[0], r // 4), max(bg[1], g // 4), max(bg[2], b // 4)
            for y in range(int(y0) + 1, int(y0 + rh) - 1):
                for x in range(int(x0) + 1, int(x0 + rw) - 1):
                    _px(x, y, fr, fg, fb)

    _rect(0, 0, W, H, brd, fill=False)

    if mode == 0:
        bars = [0.55, 0.28, 0.92]
        cw = (W - 80) // 3
        for i in range(3):
            x = 20 + i * (cw + 20)
            _rect(x, 18, cw, 82, cols[i], fill=True)
            _rect(x + 14, 68, cw - 28, 14, cols[i], fill=False)
            for bx in range(x + 16, x + 16 + int((cw - 32) * bars[i])):
                for by in range(70, 80):
                    _px(bx, by, cols[i][0], cols[i][1], cols[i][2])
            for px_i in range(28):
                py = 42 - int(math.sin(px_i * 0.25) * (8 + i * 5))
                _px(x + 18 + px_i * 4, py, cols[i][0], cols[i][1], cols[i][2])
                _px(x + 18 + px_i * 4, py + 1, cols[i][0], cols[i][1], cols[i][2])

    elif mode == 1:
        _rect(28, 46, W - 56, 26, brd, fill=False)
        lim_x = 28 + int((W - 56) * 0.68)
        for x in range(30, lim_x):
            for y in range(48, 70):
                _px(x, y, cols[0][0], cols[0][1], cols[0][2])
        for x in range(lim_x, W - 30):
            for y in range(48, 70):
                _px(x, y, cols[2][0], cols[2][1], cols[2][2])
        for y in range(26, 92):
            for dx in (-1, 0, 1):
                _px(lim_x + dx, y, cols[1][0], cols[1][1], cols[1][2])

    elif mode == 2:
        _rect(28, 30, W - 56, 58, brd, fill=True)
        for s in range(4):
            _rect(46 + s * 62, 48, 48, 22, cols[0], fill=True)
        for gi, gc in enumerate(cols):
            gx = W - 215 + gi * 58
            _rect(gx, 40, 48, 38, gc, fill=True)
            for p in range(42):
                py = 60 + int(math.sin(p * 0.22 + gi * 1.4) * 12)
                _px(gx + 3 + p, py, gc[0], gc[1], gc[2])
                _px(gx + 3 + p, py + 1, gc[0], gc[1], gc[2])

    elif mode == 3:
        _rect(28, 20, 175, 78, cols[1], fill=True)
        for p in range(150):
            py = 58 + int(math.sin(p * 0.35) * 20)
            _px(40 + p, py, cols[1][0], cols[1][1], cols[1][2])
            _px(40 + p, py + 1, cols[1][0], cols[1][1], cols[1][2])
        for c in range(4):
            cy = 24 + c * 20
            _rect(225, cy, 300, 13, cols[0], fill=False)
            for bx in range(227, 523):
                for by in range(cy + 2, cy + 11):
                    _px(bx, by, cols[0][0], cols[0][1], cols[0][2])

    else:
        # Уникальный баннер для вкладки FAQ (Частые вопросы): бейдж "?" и 3 карточки "Вопрос -> Ответ"
        _rect(26, 18, 96, 82, cols[0], fill=True)
        q_pts = [
            (62, 34, 24, 6), (80, 40, 6, 14), (68, 52, 18, 6),
            (68, 58, 6, 12), (68, 76, 6, 6)
        ]
        for qx, qy, qw, qh in q_pts:
            for yy in range(qy, qy + qh):
                for xx in range(qx, qx + qw):
                    _px(xx, yy, cols[0][0], cols[0][1], cols[0][2])

        for row_i in range(3):
            ry = 18 + row_i * 29
            col_r = cols[row_i % len(cols)]
            _rect(138, ry, 396, 23, col_r, fill=True)
            _rect(146, ry + 6, 14, 11, col_r, fill=False)
            for bx in range(168, 168 + (310 - row_i * 42)):
                for by in range(ry + 9, ry + 14):
                    _px(bx, by, col_r[0], col_r[1], col_r[2])

    pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(buf)), GdkPixbuf.Colorspace.RGB, False, 8, W, H, W * 3)
    return Gtk.Image.new_from_pixbuf(pb)

_HELP_CONTENT = {
    "Русский": {
        "win_title": "📖 Справка и руководство — auto-cpufreq mod by VanSerhii",
        "close": "Закрыть справку",
        "tabs": [
            ("🚀 Основы и профили",
             "<b>Управление питанием и частотой процессора</b>\n\n"
             "• <b>По умолчанию (Авто)</b> — рекомендованный интеллектуальный режим. Демон сам повышает частоту при нагрузке и снижает её в простое для экономии заряда и тишины.\n"
             "• <b>Энергосбережение (Эко)</b> — удерживает минимальные частоты и отключает Turbo Boost. Идеально для работы от батареи и просмотра фильмов.\n"
             "• <b>Производительность</b> — максимальный отклик системы для тяжёлых задач.\n\n"
             "<b>🎨 Скины и языки (Меню ☰):</b> выберите любую из 10 тем оформления (включая <i>Аврора Pro</i> и <i>Fallout Pip-Boy</i>) и один из 11 языков — настройки сохраняются автоматически."),
            ("🛡️ Smart Guard и отчёты",
             "<b>Интеллектуальная защита и автоматизация</b>\n\n"
             "• <b>Термозащита при перегреве</b> — если температура процессора достигает выбранного порога (например, 80 °C), система автоматически ограничивает частоты до безопасного охлаждения.\n"
             "• <b>Авто: Сеть / Батарея</b> — автоматически включает производительность при подключении зарядного устройства и энергосбережение при переходе на аккумулятор.\n"
             "• <b>Игровой триггер</b> — автоматический буст при высокой нагрузке на ЦП.\n"
             "• <b>⚙️ Профили питания (Сеть / Батарея)</b> (в меню ☰) — удобный визуальный редактор файла <i>/etc/auto-cpufreq.conf</i> для раздельной настройки режимов от сети и от аккумулятора.\n• <b>🔍 Топ-5 процессов по нагрузке ЦП</b> — живой монитор самых прожорливых программ с возможностью завершить зависший процесс в один клик.\n• <b>💾 Сохранить отчёт телеметрии</b> — формирует подробный отчёт из 4 разделов (паспорт ЦП, датчики, статистика Мин/Средн/Макс) в папку «Документы»."),
            ("📊 Виджет панели GNOME",
             "<b>Живой мониторинг прямо на верхней панели Ubuntu</b>\n\n"
             "• В верхней панели отображаются текущие показатели и <b>3 живых мини-графика</b> (Частота · Температура · Нагрузка).\n"
             "• При нажатии на виджет открывается карточка с большими графиками, напряжением ядра (V), мощностью (W), временем работы и быстрым переключением режимов.\n"
             "• В меню <b>☰ → 📊 Индикатор верхней панели</b> можно включить или отключить сам виджет, выбрать отображаемые датчики (GHz, °C, W, %, графики) и его расположение (Слева / По центру / Справа)."),
            ("🧪 Экспериментальные функции",
             "<b>Продвинутые инструменты для опытных пользователей</b>\n\n"
             "• <b>Управление частотой процессора</b> — открывает панель ручной фиксации частот (800 / 1400 / 2300 МГц). При отключении частота возвращается в безопасный режим Авто.\n"
             "• <b>Авто-турбо для игр и рендера</b> — отслеживает запуск Steam, Blender, OBS, Lutris, FFmpeg и автоматически включает режим Производительность. Список процессов можно изменить в пункте <b>«📝 Список приложений для Авто-турбо»</b>.\n"
             "• <b>♻️ Сбросить настройки интерфейса</b> (в меню ☰) — возвращает скин <i>Аврора Pro</i>, виджет и безопасный режим к заводским значениям.\n• <b>🔥 Тест нагрузки ЦП (30 сек – 5 мин)</b> — нагружает все потоки процессора на 100% с крупным таймером на экране и настраиваемым порогом авто-остановки (80 / 88 / 95 / 100 °C — например, 95 °C для современных Intel Alder Lake и AMD Ryzen).")
        ]
    },
    "English": {
        "win_title": "📖 User Guide &amp; Help — auto-cpufreq mod by VanSerhii",
        "close": "Close Guide",
        "tabs": [
            ("🚀 Basics &amp; Profiles",
             "<b>CPU Power &amp; Frequency Management</b>\n\n"
             "• <b>Default (Auto)</b> — recommended smart mode. Dynamically scales CPU clocks under load and drops them when idle.\n"
             "• <b>Powersave (Eco)</b> — locks lower frequencies and disables Turbo Boost for maximum battery life.\n"
             "• <b>Performance</b> — maximum responsiveness for demanding workloads.\n\n"
             "<b>🎨 Skins &amp; Languages (Menu ☰):</b> choose from 10 themes (including <i>Aurora Pro</i> and <i>Fallout Pip-Boy</i>) and 11 languages — saved automatically."),
            ("🛡️ Smart Guard &amp; Reports",
             "<b>Intelligent Protection &amp; Automation</b>\n\n"
             "• <b>Thermal Guard</b> — automatically throttles frequencies when CPU temperature hits your threshold (e.g., 80 °C) until cooled.\n"
             "• <b>Auto AC / Battery</b> — switches between Performance on AC power and Powersave on battery.\n"
             "• <b>Gaming Trigger</b> — automatic boost under sustained CPU load.\n"
             "• <b>🔍 Top 5 CPU Processes</b> — live monitor of the most CPU-hungry apps with one-click process termination.\n• <b>💾 Export Telemetry Report</b> — saves a 4-section hardware &amp; Min/Avg/Max telemetry report to your Documents folder."),
            ("📊 GNOME Top Bar Widget",
             "<b>Live Telemetry on the Ubuntu Top Bar</b>\n\n"
             "• Displays real-time metrics alongside <b>3 live mini-charts</b> (Frequency · Temperature · Load).\n"
             "• Clicking the widget opens a detailed popover with large charts, Core Voltage (V), Power (W), Uptime, and quick mode switching.\n"
             "• Configure visibility, sensors (GHz, °C, W, %, charts), and position (Left / Center / Right) in <b>☰ → 📊 Top Bar Indicator</b>."),
            ("🧪 Experimental Features",
             "<b>Advanced Tools for Enthusiasts</b>\n\n"
             "• <b>CPU Frequency Control</b> — unlocks manual frequency locks (800 / 1400 / 2300 MHz).\n"
             "• <b>Auto-Turbo for Games &amp; Render</b> — detects Steam, Blender, OBS, Lutris, FFmpeg and activates Performance mode automatically. Customize the process list via <b>«📝 Edit Auto-Turbo Apps List»</b>.\n"
             "• <b>🔥 CPU Stress Test (30s – 5 min)</b> — loads all CPU threads to 100% with a large countdown HUD and a customizable auto-stop limit (80 / 88 / 95 / 100 °C — e.g. 95 °C for modern Intel Alder Lake &amp; AMD Ryzen CPUs).")
        ]
    }
}

def open_help_window():
    import lang_ui
    cur_lang = lang_ui.state.get("lang", "English")
    if cur_lang == "Українська":
        cur_lang = "Русский"
    data = _HELP_CONTENT.get(cur_lang, _HELP_CONTENT["English"])

    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    win_t = data.get("win_title") or data.get("title") or "Help"
    win = Gtk.Window(title=win_t)
    if parent_win:
        win.set_transient_for(parent_win)
    win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    win.set_default_size(600, 440)

    root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    root_box.set_margin_top(12); root_box.set_margin_bottom(12)
    root_box.set_margin_start(14); root_box.set_margin_end(14)

    nb = Gtk.Notebook()
    for idx, (tab_title, body_markup) in enumerate(data["tabs"]):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.set_margin_top(12); page.set_margin_bottom(12)
        page.set_margin_start(12); page.set_margin_end(12)

        page.pack_start(_make_banner_widget(idx), False, False, 0)

        lbl = Gtk.Label()
        lbl.set_markup(body_markup)
        lbl.set_line_wrap(True)
        lbl.set_xalign(0.0)
        lbl.set_yalign(0.0)
        page.pack_start(lbl, True, True, 0)

        nb.append_page(page, Gtk.Label(label=tab_title))

    root_box.pack_start(nb, True, True, 0)

    _close_map = {"Français": "Fermer", "Español": "Cerrar", "Português": "Fechar", "Italiano": "Chiudi", "中文": "关闭", "日本語": "閉じる", "Русский": "Закрыть", "Українська": "Закрити", "Polski": "Zamknij", "Deutsch": "Schließen"}
    btn_close = Gtk.Button(label=data.get("close") or _close_map.get(cur_lang, "Close"))
    btn_close.connect("clicked", lambda _: win.destroy())
    root_box.pack_start(btn_close, False, False, 0)

    win.add(root_box)
    win.show_all()

def _inject_help_menu():
    import lang_ui
    tr = lang_ui._map_text
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            menus = [w.get_popup()] if (isinstance(w, Gtk.MenuButton) and w.get_popup()) else ([w] if isinstance(w, Gtk.Menu) else [])
            for m in menus:
                if getattr(m, "_help_menu_ok", False):
                    continue
                texts = [i.get_label() or "" for i in m.get_children() if hasattr(i, "get_label")]
                if not any(x in t for t in texts for x in ("Интервал", "Інтервал", "Refresh", "Interwał", "Aktualisierungs", "Intervalle", "Intervalo", "Intervallo", "刷新", "更新間隔", "программе", "програму", "About", "O programie", "Über", "À propos", "Acerca", "Sobre", "Informazioni", "关于", "について")):
                    continue
                m._help_menu_ok = True
                mi_help = Gtk.MenuItem(label=tr("User Guide"))
                mi_help.connect("activate", lambda _: open_help_window())
                m.insert(mi_help, max(0, len(m.get_children()) - 1))
                mi_help.show_all()
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(650, _inject_help_menu)

_HELP_CONTENT["Українська"] = {
    "win_title": "📖 Довідка та посібник — auto-cpufreq mod by VanSerhii",
    "close": "Закрити довідку",
    "tabs": [
        ("🚀 Основи та профілі",
         "<b>Керування живленням та частотою процесора</b>\n\n"
         "• <b>За замовчуванням (Авто)</b> — рекомендований інтелектуальний режим. Демон сам підвищує частоту під навантаженням і знижує її у простої.\n"
         "• <b>Енергозбереження (Еко)</b> — утримує мінімальні частоти та вимикає Turbo Boost. Ідеально для роботи від батареї.\n"
         "• <b>Продуктивність</b> — максимальна швидкодія системи для важких завдань.\n\n"
         "<b>🎨 Скіни та мови (Меню ☰):</b> оберіть будь-яку з 10 тем оформлення (зокрема <i>Аврора Pro</i> та <i>Fallout Pip-Boy</i>) і одну з 11 мов."),
        ("🛡️ Smart Guard та звіти",
         "<b>Інтелектуальний захист та автоматизація</b>\n\n"
         "• <b>Термозахист при перегріві</b> — автоматично обмежує частоти при досягненні порогу температури (наприклад, 80 °C) до охолодження.\n"
         "• <b>Авто: Мережа / Батарея</b> — перемикає продуктивність від мережі та енергозбереження від акумулятора.\n"
         "• <b>🔍 Топ-5 процесів за навантаженням ЦП</b> — живий монітор найвимогливіших програм із можливістю завершити завислий процес в один клік.\n• <b>💾 Зберегти звіт телеметрії</b> — зберігає детальний звіт із 4 розділів у папку «Документи»."),
        ("📊 Віджет панелі GNOME",
         "<b>Живий моніторинг на верхній панелі Ubuntu</b>\n\n"
         "• Відображає поточні показники та <b>3 живі міні-графіки</b> (Частота · Температура · Навантаження).\n"
         "• Натискання на віджет відкриває картку з великими графіками, напругою (V), потужністю (W) та швидким вибором режиму.\n"
         "• Налаштування датчиків і позиції (Ліворуч / По центру / Праворуч) доступні в <b>☰ → 📊 Індикатор верхньої панелі</b>."),
        ("🧪 Експериментальні функції",
         "<b>Розширені інструменти для досвідчених користувачів</b>\n\n"
         "• <b>Керування частотою процесора</b> — відкриває панель ручної фіксації частот (800 / 1400 / 2300 МГц).\n"
         "• <b>Авто-турбо для ігор та рендеру</b> — автоматично вмикає режим Продуктивність під час запуску Steam, Blender, OBS, Lutris.\n"
         "• <b>🔥 Тест навантаження ЦП (30 сек – 5 хв)</b> — навантажує всі потоки на 100% з великим таймером на екрані та налаштовуваним порогом автозупинки (80 / 88 / 95 / 100 °C для сучасних Intel Alder Lake та AMD Ryzen).")
    ]
}

_HELP_CONTENT["Polski"] = {
    "win_title": "📖 Pomoc i instrukcja — auto-cpufreq mod by VanSerhii",
    "close": "Zamknij pomoc",
    "tabs": [
        ("🚀 Podstawy i profile",
         "<b>Zarządzanie energią i częstotliwością CPU</b>\n\n"
         "• <b>Domyślnie (Auto)</b> — zalecany tryb inteligentny. Automatycznie skaluje taktowanie pod obciążeniem.\n"
         "• <b>Oszczędzanie energii (Eko)</b> — utrzymuje niskie taktowanie i wyłącza Turbo Boost dla dłuższej pracy na baterii.\n"
         "• <b>Wydajność</b> — maksymalna responsywność systemu.\n\n"
         "<b>🎨 Skórki i języki (Menu ☰):</b> wybierz jeden z 10 motywów (w tym <i>Aurora Pro</i> i <i>Fallout Pip-Boy</i>) oraz jeden z 11 języków."),
        ("🛡️ Smart Guard i raporty",
         "<b>Inteligentna ochrona i automatyzacja</b>\n\n"
         "• <b>Ochrona termiczna</b> — ogranicza taktowanie po przekroczeniu progu temperatury (np. 80 °C).\n"
         "• <b>Auto: Zasilacz / Bateria</b> — automatycznie przełącza profile zasilania.\n"
         "• <b>💾 Eksportuj raport telemetrii</b> — zapisuje szczegółowy raport sprzętowy w folderze Dokumenty."),
        ("📊 Widżet paska GNOME",
         "<b>Monitoring na żywo na górnym pasku Ubuntu</b>\n\n"
         "• Wyświetla bieżące parametry oraz <b>3 mini-wykresy na żywo</b> (Częstotliwość · Temperatura · Obciążenie).\n"
         "• Kliknięcie otwiera panel z dużymi wykresami, napięciem (V), mocą (W) i przełącznikiem trybów.\n"
         "• Konfiguracja widoczności i pozycji (Po lewej / Na środku / Po prawej) znajduje się w <b>☰ → 📊 Wskaźnik górnego paska</b>."),
        ("🧪 Ustawienia eksperymentalne",
         "<b>Zaawansowane narzędzia dla entuzjastów</b>\n\n"
         "• <b>Sterowanie częstotliwością CPU</b> — ręczna blokada taktowania (800 / 1400 / 2300 MHz).\n"
         "• <b>Auto-Turbo dla gier i renderu</b> — automatycznie włącza tryb Wydajność dla Steam, Blender, OBS, Lutris.\n"
         "• <b>🔥 Test obciążenia CPU (30s)</b> — obciąża wszystkie wątki w 100% z dużym licznikiem czasu i zabezpieczeniem przy 88 °C.")
    ]
}

_HELP_CONTENT["Deutsch"] = {
    "win_title": "📖 Hilfe &amp; Handbuch — auto-cpufreq mod by VanSerhii",
    "close": "Schließen",
    "tabs": [
        ("🚀 Grundlagen &amp; Profile",
         "<b>CPU-Energie- und Frequenzverwaltung</b>\n\n"
         "• <b>Standard (Auto)</b> — empfohlener intelligenter Modus für optimale Balance.\n"
         "• <b>Energiesparen (Öko)</b> — niedrige Taktraten und deaktivierter Turbo Boost für maximale Akkulaufzeit.\n"
         "• <b>Leistung</b> — maximale Reaktionsgeschwindigkeit.\n\n"
         "<b>🎨 Designs &amp; Sprachen (Menü ☰):</b> 10 Themes (inkl. <i>Aurora Pro</i> und <i>Fallout Pip-Boy</i>) und 11 Sprachen."),
        ("🛡️ Smart Guard &amp; Berichte",
         "<b>Intelligenter Schutz &amp; Automatisierung</b>\n\n"
         "• <b>Überhitzungsschutz</b> — drosselt Frequenzen automatisch ab dem eingestellten Temperaturlimit (z. B. 80 °C).\n"
         "• <b>Auto: Netzteil / Akku</b> — automatischer Profilwechsel.\n"
         "• <b>💾 Telemetriebericht speichern</b> — speichert einen detaillierten Bericht im Ordner Dokumente."),
        ("📊 GNOME-Leisten-Widget",
         "<b>Live-Telemetrie in der oberen Leiste</b>\n\n"
         "• Zeigt Echtzeitwerte und <b>3 Live-Mini-Diagramme</b> (Frequenz · Temperatur · Auslastung).\n"
         "• Konfiguration unter <b>☰ → 📊 Leisten-Indikator</b>."),
        ("🧪 Experimentelle Funktionen",
         "<b>Erweiterte Werkzeuge</b>\n\n"
         "• <b>CPU-Frequenzsteuerung</b> — manuelle Frequenzsperre (800 / 1400 / 2300 MHz).\n"
         "• <b>Auto-Turbo für Spiele &amp; Render</b> — aktiviert Leistung automatisch bei Steam, Blender, OBS.\n"
         "• <b>🔥 CPU-Stresstest (30s)</b> — 100% Auslastung mit Countdown-Anzeige und Auto-Stopp bei 88 °C.")
    ]
}

def open_help_window():
    import lang_ui
    cur_lang = lang_ui.state.get("lang", "English")
    data = _HELP_CONTENT.get(cur_lang, _HELP_CONTENT["English"])

    parent_win = next((w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.Window)), None)
    win = Gtk.Window(title=data.get("win_title") or data.get("title") or "Help")
    if parent_win:
        win.set_transient_for(parent_win)
    win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
    win.set_default_size(600, 440)

    root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    root_box.set_margin_top(12); root_box.set_margin_bottom(12)
    root_box.set_margin_start(14); root_box.set_margin_end(14)

    nb = Gtk.Notebook()
    for idx, (tab_title, body_markup) in enumerate(data["tabs"]):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.set_margin_top(12); page.set_margin_bottom(12)
        page.set_margin_start(12); page.set_margin_end(12)
        page.pack_start(_make_banner_widget(idx), False, False, 0)
        lbl = Gtk.Label()
        lbl.set_markup(body_markup)
        lbl.set_line_wrap(True)
        lbl.set_xalign(0.0)
        lbl.set_yalign(0.0)
        page.pack_start(lbl, True, True, 0)
        nb.append_page(page, Gtk.Label(label=tab_title))

    root_box.pack_start(nb, True, True, 0)
    _cmap = {"Français": "Fermer", "Español": "Cerrar", "Português": "Fechar", "Italiano": "Chiudi", "中文": "关闭", "日本語": "閉じる", "Русский": "Закрыть", "Українська": "Закрити", "Polski": "Zamknij", "Deutsch": "Schließen"}
    btn_close = Gtk.Button(label=data.get("close") or _cmap.get(cur_lang, "Close"))
    btn_close.connect("clicked", lambda _: win.destroy())
    root_box.pack_start(btn_close, False, False, 0)
    win.add(root_box)
    win.show_all()

# Добавляем 5-ю вкладку FAQ во все языковые разделы справки
_FAQ_TABS = {
    "Русский": (
        "❓ Частые вопросы (FAQ)",
        "<b>Ответы на частые вопросы пользователей</b>\n\n"
        "• <b>Почему после установки не появился виджет на верхней панели?</b>\n"
        "  GNOME Shell загружает новые расширения только при старте сессии. Просто нажмите «Выйти» и войдите в систему заново.\n\n"
        "• <b>Где сохраняются отчёты телеметрии?</b>\n"
        "  В вашей папке <i>«Документы»</i> (<i>~/Документы</i> или <i>~/Documents</i>) в виде текстового файла на выбранном языке.\n\n"
        "• <b>Безопасен ли настраиваемый тест нагрузки ЦП (30 сек – 5 мин)?</b>\n"
        "  Да: тест автоматически прервётся, если температура процессора достигнет выбранного вами лимита (по умолчанию 88 °C, или 95–100 °C для современных горячих ЦП).\n\n"
        "• <b>Как вернуть настройки к заводским?</b>\n"
        "  Нажмите <i>☰ → ♻️ Сбросить настройки интерфейса</i>."
    ),
    "Українська": (
        "❓ Часті запитання (FAQ)",
        "<b>Відповіді на часті запитання користувачів</b>\n\n"
        "• <b>Чому після встановлення не з'явився віджет на верхній панелі?</b>\n"
        "  GNOME Shell завантажує нові розширення лише під час входу в сесію. Перезайдіть у систему («Вийти» → «Увійти»).\n\n"
        "• <b>Де зберігаються звіти телеметрії?</b>\n"
        "  У вашій папці <i>«Документи»</i> у вигляді текстового файлу вибраною мовою.\n\n"
        "• <b>Чи безпечний налаштовуваний тест навантаження ЦП (30 сек – 5 хв)?</b>\n"
        "  Так: тест автоматично зупиниться, якщо температура досягне 88 °C.\n\n"
        "• <b>Як повернути стандартні налаштування?</b>\n"
        "  Натисніть <i>☰ → ♻️ Скинути налаштування інтерфейсу</i>."
    ),
    "Polski": (
        "❓ Częste pytania (FAQ)",
        "<b>Odpowiedzi na najczęstsze pytania</b>\n\n"
        "• <b>Dlaczego widżet na górnym pasku nie pojawił się od razu po instalacji?</b>\n"
        "  GNOME Shell ładuje nowe rozszerzenia po ponownym zalogowaniu do sesji.\n\n"
        "• <b>Gdzie zapisywane są raporty telemetrii?</b>\n"
        "  W folderze <i>Dokumenty</i> w wybranym języku interfejsu.\n\n"
        "• <b>Czy 30-sekundowy test obciążenia CPU jest bezpieczny?</b>\n"
        "  Tak — test przerwie się automatycznie po osiągnięciu 88 °C."
    ),
    "Deutsch": (
        "❓ Häufige Fragen (FAQ)",
        "<b>Antworten auf häufige Fragen</b>\n\n"
        "• <b>Warum erscheint das Leisten-Widget nach der Installation nicht sofort?</b>\n"
        "  GNOME Shell lädt neue Erweiterungen erst nach einer Neuanmeldung der Sitzung.\n\n"
        "• <b>Wo werden Telemetrieberichte gespeichert?</b>\n"
        "  Im Ordner <i>Dokumente</i> in der gewählten Sprache.\n\n"
        "• <b>Ist der 30-Sekunden-CPU-Stresstest sicher?</b>\n"
        "  Ja — bei 88 °C wird der Test automatisch abgebrochen."
    ),
    "English": (
        "❓ FAQ",
        "<b>Frequently Asked Questions</b>\n\n"
        "• <b>Why didn't the Top Bar widget appear immediately after installation?</b>\n"
        "  GNOME Shell loads new extensions on session login. Simply Log Out and Log In once.\n\n"
        "• <b>Where are telemetry reports saved?</b>\n"
        "  In your <i>Documents</i> folder as a formatted text file in your active language.\n\n"
        "• <b>Is the customizable CPU Stress Test (30s – 5 min) safe?</b>\n"
        "  Yes — it automatically aborts if CPU temperature reaches your selected limit (88 °C default, or 95–100 °C for modern CPUs).\n\n"
        "• <b>How do I restore default UI settings?</b>\n"
        "  Click <i>☰ → ♻️ Reset Interface Settings</i>."
    )
}

for _lng, _tab_tuple in _FAQ_TABS.items():
    if _lng in _HELP_CONTENT and len(_HELP_CONTENT[_lng]["tabs"]) == 4:
        _HELP_CONTENT[_lng]["tabs"].append(_tab_tuple)


# Описание журнала пиков/CSV и новых функций верхнего виджета во всех языках справки
_EXTRA_HELP_ADDONS = {
    "Русский": (
        "\n• <b>📊 Пики / CSV</b> — журнал пиковых нагрузок за сессию (максимальная температура, частота и загрузка ЦП с точным временем) и экспорт мультиязычного отчёта в папку «Документы».",
        "\n• <b>🔌 Питание и 🎨 Скины виджета</b> — отображение статуса сети/батареи прямо в карточке, а также встроенный выбор из 6 цветовых тем и ползунок прозрачности (35–100%)."
    ),
    "Українська": (
        "\n• <b>📊 Піки / CSV</b> — журнал пікових навантажень за сесію (максимальна температура, частота та завантаження ЦП із точним часом) та експорт багатомовного звіту у папку «Документи».",
        "\n• <b>🔌 Живлення та 🎨 Скіни віджета</b> — відображення статусу мережі/батареї у картці, а також вибір із 6 тем оформлення та повзунок прозорості (35–100%)."
    ),
    "Polski": (
        "\n• <b>📊 Szczyty / CSV</b> — dziennik szczytowych obciążeń sesji (maks. temperatura, taktowanie i obciążenie CPU z dokładnym czasem) oraz eksport raportu CSV do folderu Dokumenty.",
        "\n• <b>🔌 Zasilanie i 🎨 Skórki widżetu</b> — status zasilacza/baterii w karcie oraz wybór spośród 6 motywów kolorystycznych i suwak przezroczystości (35–100%)."
    ),
    "Deutsch": (
        "\n• <b>📊 Spitzenwerte / CSV</b> — Sitzungsprotokoll der Spitzenlasten (max. Temperatur, Takt und CPU-Last mit Uhrzeit) sowie mehrsprachiger CSV-Export in den Ordner Dokumente.",
        "\n• <b>🔌 Stromstatus &amp; 🎨 Widget-Designs</b> — Netzteil-/Akkustatus direkt in der Karte sowie 6 Farbthemes und Transparenz-Regler (35–100%)."
    ),
    "English": (
        "\n• <b>📊 Peaks / CSV</b> — session peak loads log (maximum temperature, frequency, and CPU load with timestamps) and multilingual CSV report export to your Documents folder.",
        "\n• <b>🔌 Power Status &amp; 🎨 Widget Skins</b> — live AC/Battery indicator in the popover plus 6 built-in color themes and an opacity slider (35–100%)."
    )
}

for _lng, (_rep_add, _wid_add) in _EXTRA_HELP_ADDONS.items():
    if _lng in _HELP_CONTENT and len(_HELP_CONTENT[_lng]["tabs"]) >= 3:
        t1_title, t1_body = _HELP_CONTENT[_lng]["tabs"][1]
        if "CSV" not in t1_body:
            _HELP_CONTENT[_lng]["tabs"][1] = (t1_title, t1_body + _rep_add)
        t2_title, t2_body = _HELP_CONTENT[_lng]["tabs"][2]
        if "35–100%" not in t2_body:
            _HELP_CONTENT[_lng]["tabs"][2] = (t2_title, t2_body + _wid_add)


_FULL_MANUAL_PART3 = {
    "Français": {
        "title": "Manuel d'utilisation — auto-cpufreq mod by VanSerhii",
        "tabs": [
            ("⚡ Contrôle CPU", (
                "<b>1. Modes du processeur (Governor)</b>\n"
                "• <b>Par défaut (Auto)</b> — gestion intelligente : réduit les fréquences au repos pour économiser la batterie et les augmente instantanément en charge.\n"
                "• <b>Économie d'énergie (Powersave)</b> — maintient des fréquences basses et une tension Vcore réduite pour une autonomie maximale.\n"
                "• <b>Performance</b> — verrouille des fréquences élevées pour les jeux et tâches lourdes.\n\n"
                "<b>2. Turbo Boost &amp; Paramètres avancés</b>\n"
                "• Contrôle du Turbo Boost (<i>Auto / Jamais / Toujours</i>) pour réduire la chauffe de 10–20 °C, limites de fréquences (MHz), seuils de charge de batterie et Bluetooth au démarrage."
            )),
            ("🔌 Moniteur d'alimentation", (
                "<b>Fenêtre «⚡ Power» — surveillance en temps réel des tensions, courants et puissances (1 s) :</b>\n\n"
                "• <b>🔌 Alimentation &amp; Batterie :</b> statut secteur (<i>AC Online/Offline</i>), tension actuelle vs minimale, courant (A), puissance (W), santé de la batterie et <b>pile CMOS (CR2032 / RTC)</b>.\n"
                "• <b>🧠 Processeur &amp; 🎮 GPU :</b> tension exacte du cœur CPU (<i>Vcore</i>), puissance estimée (W), tension GPU (<i>VDDC</i>), fréquence et température.\n"
                "• <b>📟 Tous les capteurs système (hwmon) :</b> détection automatique des rails de tension et courant avec adaptation aux 10 thèmes."
            )),
            ("🛡️ Smart Guard &amp; CSV", (
                "<b>1. Smart Guard</b>\n"
                "• <b>Protection thermique</b> (70–95 °C), <b>Profil auto (Secteur / Batterie)</b> et <b>Auto-Boost en charge</b>.\n\n"
                "<b>2. Journal «📊 Pics / CSV»</b>\n"
                "• Enregistre les pics de température, fréquence et charge CPU avec horodatage et exporte un rapport CSV multilingue (<i>Maximum / Moyenne / Minimum</i>) dans le dossier <i>Documents</i>."
            )),
            ("📊 Widget &amp; Thèmes", (
                "<b>1. Widget panneau GNOME &amp; Quick Settings</b>\n"
                "• Fréquence et température CPU en direct, graphique de charge, <b>Top 5 des processus CPU</b>, indicateur d'alimentation (masqué sur PC fixe), <b>6 thèmes intégrés (🎨)</b> et <b>opacité (35–100%)</b>.\n\n"
                "<b>2. Personnalisation (Menu «≡»)</b>\n"
                "• <b>10 thèmes graphiques</b>, <b>11 langues</b> et intervalle de rafraîchissement (1, 2 ou 5 s)."
            )),
        ]
    },
    "Español": {
        "title": "Manual de usuario — auto-cpufreq mod by VanSerhii",
        "tabs": [
            ("⚡ Control de CPU", (
                "<b>1. Modos del procesador (Governor)</b>\n"
                "• <b>Predeterminado (Auto)</b> — escalado inteligente: reduce frecuencias en reposo para ahorrar batería y las eleva al instante bajo carga.\n"
                "• <b>Ahorro de energía (Powersave)</b> — mantiene frecuencias bajas y menor voltaje Vcore para máxima autonomía.\n"
                "• <b>Rendimiento (Performance)</b> — fija frecuencias altas para juegos y tareas exigentes.\n\n"
                "<b>2. Turbo Boost y Ajustes avanzados</b>\n"
                "• Control de Turbo Boost (<i>Auto / Nunca / Siempre</i>) para reducir el calor en 10–20 °C, límites de frecuencia (MHz), umbrales de carga y Bluetooth al iniciar."
            )),
            ("🔌 Monitor de energía", (
                "<b>Ventana «⚡ Power» — monitor en tiempo real de voltajes, corrientes y potencia (1 s):</b>\n\n"
                "• <b>🔌 Fuente y Batería:</b> estado del adaptador AC, voltaje actual vs. mínimo de diseño, corriente (A), potencia (W), salud de batería y <b>pila CMOS (CR2032 / RTC)</b>.\n"
                "• <b>🧠 Procesador y 🎮 GPU:</b> voltaje exacto del núcleo CPU (<i>Vcore</i>), consumo (W), voltaje GPU (<i>VDDC</i>), frecuencia y temperatura.\n"
                "• <b>📟 Todos los sensores del sistema (hwmon):</b> escaneo automático de líneas de voltaje y corriente adaptado a los 10 temas."
            )),
            ("🛡️ Smart Guard y CSV", (
                "<b>1. Smart Guard</b>\n"
                "• <b>Protección térmica</b> (70–95 °C), <b>Perfil automático (Corriente / Batería)</b> y <b>Auto-Boost en juegos y carga</b>.\n\n"
                "<b>2. Registro «📊 Picos / CSV»</b>\n"
                "• Registra picos de temperatura, frecuencia y carga con hora exacta y exporta informes CSV multilingües (<i>Máximo / Promedio / Mínimo</i>) a la carpeta <i>Documentos</i>."
            )),
            ("📊 Widget y Temas", (
                "<b>1. Widget superior GNOME y Quick Settings</b>\n"
                "• Frecuencia y temperatura en vivo, gráfico de carga, <b>Top 5 procesos de CPU</b>, indicador de energía (oculto en PC de escritorio), <b>6 temas (🎨)</b> y <b>opacidad (35–100%)</b>.\n\n"
                "<b>2. Personalización (Menú «≡»)</b>\n"
                "• <b>10 temas visuales</b>, <b>11 idiomas</b> e intervalo de actualización (1, 2 o 5 s)."
            )),
        ]
    },
    "Português": {
        "title": "Manual do utilizador — auto-cpufreq mod by VanSerhii",
        "tabs": [
            ("⚡ Controlo de CPU", (
                "<b>1. Modos do processador (Governor)</b>\n"
                "• <b>Predefinido (Auto)</b> — gestão inteligente: reduz frequências em repouso para poupar bateria e aumenta sob carga.\n"
                "• <b>Poupança de energia (Powersave)</b> — mantém frequências mínimas e menor tensão Vcore para maior autonomia.\n"
                "• <b>Desempenho (Performance)</b> — fixa frequências altas para jogos e tarefas pesadas.\n\n"
                "<b>2. Turbo Boost e Definições avançadas</b>\n"
                "• Controlo do Turbo Boost (<i>Auto / Nunca / Sempre</i>) para reduzir o aquecimento em 10–20 °C, limites de frequência (MHz), limites de carga e Bluetooth no arranque."
            )),
            ("🔌 Monitor de energia", (
                "<b>Janela «⚡ Power» — monitorização em tempo real de tensões, correntes e potência (1 s):</b>\n\n"
                "• <b>🔌 Fonte e Bateria:</b> estado AC (<i>Online/Offline</i>), tensão atual vs. mínima, corrente (A), potência (W), saúde da bateria e <b>pilha CMOS (CR2032 / RTC)</b>.\n"
                "• <b>🧠 Processador e 🎮 GPU:</b> tensão exata do núcleo CPU (<i>Vcore</i>), consumo (W), tensão GPU (<i>VDDC</i>), frequência e temperatura.\n"
                "• <b>📟 Todos os sensores do sistema (hwmon):</b> leitura automática de todas as linhas de tensão adaptada aos 10 temas."
            )),
            ("🛡️ Smart Guard e CSV", (
                "<b>1. Smart Guard</b>\n"
                "• <b>Proteção térmica</b> (70–95 °C), <b>Perfil automático (Tomada / Bateria)</b> e <b>Auto-Boost sob carga</b>.\n\n"
                "<b>2. Registo «📊 Picos / CSV»</b>\n"
                "• Guarda picos de temperatura, frequência e carga com hora exata e exporta relatórios CSV multilingues (<i>Máximo / Média / Mínimo</i>) para a pasta <i>Documentos</i>."
            )),
            ("📊 Widget e Temas", (
                "<b>1. Widget superior GNOME e Quick Settings</b>\n"
                "• Frequência e temperatura ao vivo, gráfico de carga, <b>Top 5 processos CPU</b>, estado de energia (oculto em PCs fixos), <b>6 temas (🎨)</b> e <b>opacidade (35–100%)</b>.\n\n"
                "<b>2. Personalização (Menu «≡»)</b>\n"
                "• <b>10 temas visuais</b>, <b>11 idiomas</b> e intervalo de atualização (1, 2 ou 5 s)."
            )),
        ]
    },
}
_HELP_CONTENT.update(_FULL_MANUAL_PART3)


_FULL_MANUAL_PART4 = {
    "Italiano": {
        "title": "Manuale utente — auto-cpufreq mod by VanSerhii",
        "tabs": [
            ("⚡ Controllo CPU", (
                "<b>1. Modalità del processore (Governor)</b>\n"
                "• <b>Predefinito (Auto)</b> — gestione intelligente: riduce le frequenze a riposo per risparmiare batteria e le aumenta sotto carico.\n"
                "• <b>Risparmio energetico (Powersave)</b> — mantiene frequenze basse e tensione Vcore ridotta per la massima autonomia.\n"
                "• <b>Prestazioni (Performance)</b> — blocca frequenze elevate per giochi e carichi pesanti.\n\n"
                "<b>2. Turbo Boost e Impostazioni avanzate</b>\n"
                "• Controllo Turbo Boost (<i>Auto / Mai / Sempre</i>) per ridurre il calore di 10–20 °C, limiti di frequenza (MHz), soglie di ricarica e Bluetooth all'avvio."
            )),
            ("🔌 Monitor alimentazione", (
                "<b>Finestra «⚡ Power» — monitoraggio in tempo reale di tensioni, correnti e potenze (1 s):</b>\n\n"
                "• <b>🔌 Alimentazione e Batteria:</b> stato rete AC (<i>Online/Offline</i>), tensione attuale vs. minima, corrente (A), potenza (W), salute batteria e <b>batteria CMOS (CR2032 / RTC)</b>.\n"
                "• <b>🧠 Processore e 🎮 GPU:</b> tensione esatta core CPU (<i>Vcore</i>), consumo (W), tensione GPU (<i>VDDC</i>), frequenza e temperatura.\n"
                "• <b>📟 Tutti i sensori di sistema (hwmon):</b> scansione automatica delle linee di tensione con colori adattati ai 10 temi."
            )),
            ("🛡️ Smart Guard e CSV", (
                "<b>1. Smart Guard</b>\n"
                "• <b>Protezione termica</b> (70–95 °C), <b>Profilo automatico (Rete AC / Batteria)</b> e <b>Auto-Boost sotto carico</b>.\n\n"
                "<b>2. Registro «📊 Picchi / CSV»</b>\n"
                "• Registra i picchi di temperatura, frequenza e carico CPU con orario e salva report CSV multilingue (<i>Massimo / Media / Minimo</i>) nella cartella <i>Documenti</i>."
            )),
            ("📊 Widget e Temi", (
                "<b>1. Widget barra superiore GNOME e Quick Settings</b>\n"
                "• Frequenza e temperatura CPU dal vivo, grafico carico, <b>Top 5 processi CPU</b>, stato alimentazione (nascosto su PC fissi), <b>6 temi (🎨)</b> e <b>opacità (35–100%)</b>.\n\n"
                "<b>2. Personalizzazione (Menu «≡»)</b>\n"
                "• <b>10 temi grafici</b>, <b>11 lingue</b> e intervallo di aggiornamento (1, 2 o 5 s)."
            )),
        ]
    },
    "中文": {
        "title": "用户手册 — auto-cpufreq mod by VanSerhii",
        "tabs": [
            ("⚡ CPU 控制", (
                "<b>1. 处理器调速模式 (Governor)</b>\n"
                "• <b>默认 (自动)</b> — 智能调节：空闲时降低频率以省电降温，高负载时瞬间提升性能。\n"
                "• <b>省电模式 (Powersave)</b> — 保持低频率与低核心电压 (Vcore)，最大化电池续航时间。\n"
                "• <b>高性能模式 (Performance)</b> — 锁定高运行频率，适合游戏、渲染与重度计算。\n\n"
                "<b>2. Turbo Boost 与高级设置</b>\n"
                "• 支持切换睿频加速 (<i>自动 / 从不 / 始终</i>) 以降低峰值温度 10–20 °C，并可设置频率上下限 (MHz)、电池充电阈值及开机蓝牙状态。"
            )),
            ("🔌 电源与电压监控", (
                "<b>«⚡ 电源» 窗口 — 实时监控所有电压、电流与功耗（每秒刷新）：</b>\n\n"
                "• <b>🔌 电源与电池：</b>显示交流电源状态 (<i>在线/离线</i>)、当前与设计最低电压、充放电电流 (A)、实时功率 (W)、电池健康度以及 <b>CMOS 纽扣电池 (CR2032 / RTC)</b> 状态。\n"
                "• <b>🧠 处理器与 🎮 显卡 (GPU)：</b>显示精确 CPU 核心电压 (<i>Vcore</i>)、估算功耗 (W)，以及 GPU 核心电压 (<i>VDDC</i>)、频率和温度。\n"
                "• <b>📟 系统所有硬件传感器 (hwmon)：</b>自动扫描主板、CPU 与显卡电压电流通道，配色自动匹配全部 10 款皮肤。"
            )),
            ("🛡️ Smart Guard 与 CSV", (
                "<b>1. 智能守护 (Smart Guard)</b>\n"
                "• <b>过热保护</b>（达到 70–95 °C 阈值时自动降频降温）、<b>电源/电池自动切换配置</b> 以及 <b>游戏与高负载自动加速</b>。\n\n"
                "<b>2. «📊 峰值 / CSV» 日志与报告</b>\n"
                "• 记录当前会话的 <b>最高温度、最高频率与最高 CPU 负载</b> 及精确时间戳。\n"
                "• 点击 <b>«💾 导出 CSV»</b> 可将多语言分析报告（含 <i>最大值 / 平均值 / 最小值</i> 汇总表）保存至 <i>文档</i> 文件夹。"
            )),
            ("📊 顶栏小部件与皮肤", (
                "<b>1. GNOME 顶栏小部件与快捷设置</b>\n"
                "• 顶栏实时显示 CPU 频率与温度，下拉卡片内含负载曲线、Vcore 电压/功耗及 <b>CPU 占用前 5 进程</b>。\n"
                "• <b>电源指示器 (🔌 交流电源 / 🔋 电池)：</b>笔记本自动显示电量与供电状态，无电池台式机自动隐藏。\n"
                "• <b>内置皮肤切换 (🎨) 与透明度：</b>支持 6 款卡片主题及 35–100% 背景透明度无损调节。\n\n"
                "<b>2. 主窗口个性化（菜单 «≡»）</b>\n"
                "• 内置 <b>10 款主题皮肤</b>、<b>11 种界面语言</b> 以及 1/2/5 秒刷新间隔选择。"
            )),
        ]
    },
    "日本語": {
        "title": "ユーザーマニュアル — auto-cpufreq mod by VanSerhii",
        "tabs": [
            ("⚡ CPU 制御", (
                "<b>1. プロセッサ動作モード (Governor)</b>\n"
                "• <b>デフォルト (自動)</b> — アイドル時は周波数を下げて省電力・静音化し、負荷時には瞬時にクロックを引き上げます。\n"
                "• <b>省電力 (Powersave)</b> — 最低周波数と低コア電圧 (Vcore) を維持し、バッテリー駆動時間を最大化します。\n"
                "• <b>パフォーマンス (Performance)</b> — ゲームや高負荷作業向けに高クロックを維持します。\n\n"
                "<b>2. Turbo Boost と詳細設定</b>\n"
                "• Turbo Boost (<i>自動 / 無効 / 常時</i>) の切り替え（ピーク温度を 10–20 °C 低減）、周波数上限・下限 (MHz)、バッテリー充電しきい値、起動時 Bluetooth 設定が可能です。"
            )),
            ("🔌 電源・電圧モニター", (
                "<b>«⚡ 電源» ウィンドウ — すべての電圧・電流・電力をリアルタイム監視（1秒更新）：</b>\n\n"
                "• <b>🔌 電源とバッテリー：</b>AC アダプタ状態 (<i>オンライン/オフライン</i>)、現在電圧と設計最小電圧、電流 (A)、電力 (W)、バッテリー劣化度、および <b>CMOS 電池 (CR2032 / RTC)</b> の状態を表示します。\n"
                "• <b>🧠 CPU と 🎮 GPU：</b>CPU コア電圧 (<i>Vcore</i>)、推定消費電力 (W)、GPU コア電圧 (<i>VDDC</i>)、クロック、温度を表示します。\n"
                "• <b>📟 全システムセンサー (hwmon)：</b>マザーボードや各チップの電圧・電流ラインを自動検出し、10種類のテーマに合わせて配色します。"
            )),
            ("🛡️ Smart Guard と CSV", (
                "<b>1. スマートガード (Smart Guard)</b>\n"
                "• <b>過熱保護</b>（70–95 °C のしきい値到達時に自動制限）、<b>AC/バッテリー自動プロファイル切替</b>、<b>高負荷・ゲーム時自動ブースト</b>。\n\n"
                "<b>2. «📊 ピーク / CSV» ログとレポート</b>\n"
                "• セッション中の <b>最高温度・最高周波数・最高 CPU 負荷</b> を時刻付きで記録し、<i>最大 / 平均 / 最小</i> サマリー付きの多言語 CSV レポートを <i>ドキュメント</i> フォルダへ保存します。"
            )),
            ("📊 ウィジェットとスキン", (
                "<b>1. GNOME トップバーウィジェット &amp; クイック設定</b>\n"
                "• トップバーに周波数と温度を常時表示し、ポップオーバーに負荷グラフ、Vcore/電力、<b>CPU 使用率トップ 5 プロセス</b>を表示します。\n"
                "• <b>電源インジケーター (🔌 AC電源 / 🔋 バッテリー)：</b>ノートPCでは充電状態を表示し、バッテリーのないデスクトップPCでは自動的に非表示になります。\n"
                "• <b>スキン切替 (🎨) と透明度：</b>6種類のテーマと 35–100% の背景透明度スライダーを搭載。\n\n"
                "<b>2. メインウィンドウ設定（メニュー «≡»）</b>\n"
                "• <b>10種類の内蔵スキン</b>、<b>11言語のUI</b>、更新間隔（1・2・5秒）を選択できます。"
            )),
        ]
    },
}
_HELP_CONTENT.update(_FULL_MANUAL_PART4)
print("ALL_11_LANGUAGES_MANUAL_LOADED:", len(_HELP_CONTENT))
