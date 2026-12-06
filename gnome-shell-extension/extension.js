import GObject from 'gi://GObject';
import St from 'gi://St';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import * as Slider from 'resource:///org/gnome/shell/ui/slider.js';
import * as QuickSettings from 'resource:///org/gnome/shell/ui/quickSettings.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const WIDGET_SKINS = {
    "Neon Cyan":      { bg: "rgba(11, 16, 27, 0.96)",   card: "rgba(20, 29, 47, 0.92)",   border: "#1e3a5f", accent: "#00e5ff", text: "#f1f5f9", sub: "#94a3b8" },
    "Emerald Matrix": { bg: "rgba(10, 22, 18, 0.96)",   card: "rgba(17, 38, 31, 0.92)",   border: "#1b4d3e", accent: "#10b981", text: "#ecfdf5", sub: "#6ee7b7" },
    "Amber Sunset":   { bg: "rgba(26, 17, 11, 0.96)",   card: "rgba(43, 28, 18, 0.92)",   border: "#6b3e1b", accent: "#f59e0b", text: "#fffbeb", sub: "#fcd34d" },
    "Cyber Purple":   { bg: "rgba(19, 13, 31, 0.96)",   card: "rgba(33, 23, 54, 0.92)",   border: "#4c1d95", accent: "#c084fc", text: "#faf5ff", sub: "#d8b4fe" },
    "Obsidian Mono":  { bg: "rgba(18, 18, 20, 0.96)",   card: "rgba(32, 32, 36, 0.92)",   border: "#3f3f46", accent: "#e4e4e7", text: "#fafafa", sub: "#a1a1aa" },
    "Arctic Light":   { bg: "rgba(241, 245, 249, 0.97)",card: "rgba(255, 255, 255, 0.95)",border: "#cbd5e1", accent: "#0284c7", text: "#0f172a", sub: "#475569" }
};
const SKIN_NAMES = Object.keys(WIDGET_SKINS);

function _getSkinConfigPath() {
    return GLib.build_filenamev([GLib.get_home_dir(), ".config", "auto-cpufreq", "ui_theme.json"]);
}

function _loadWidgetAppearance() {
    let res = { theme: "Neon Cyan", alpha: 0.96 };
    try {
        let [ok, bytes] = GLib.file_get_contents(_getSkinConfigPath());
        if (ok) {
            let data = JSON.parse(new TextDecoder().decode(bytes));
            if (data.theme && WIDGET_SKINS[data.theme]) res.theme = data.theme;
            if (typeof data.alpha === "number") res.alpha = Math.min(1.0, Math.max(0.35, data.alpha));
        }
    } catch (e) {}
    return res;
}

function _loadSavedSkinName() {
    return _loadWidgetAppearance().theme;
}

function _saveWidgetAppearance(themeName, alphaVal) {
    try {
        let cur = _loadWidgetAppearance();
        let t = themeName || cur.theme;
        let a = (typeof alphaVal === "number") ? Math.min(1.0, Math.max(0.35, alphaVal)) : cur.alpha;
        let dir = GLib.build_filenamev([GLib.get_home_dir(), ".config", "auto-cpufreq"]);
        GLib.mkdir_with_parents(dir, 0o755);
        GLib.file_set_contents(_getSkinConfigPath(), JSON.stringify({ theme: t, alpha: Number(a.toFixed(2)) }));
    } catch (e) {}
}

function _saveSkinName(name) {
    _saveWidgetAppearance(name, null);
}

function _setRgbaAlpha(rgbaStr, newAlpha) {
    return rgbaStr.replace(/rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*[0-9.]+\s*\)/, `rgba($1, $2, $3, ${newAlpha.toFixed(2)})`);
}


const MODE_FILE = '/var/tmp/amd-freq-mode.txt';
const EXP_FILE  = '/var/tmp/auto-cpufreq-exp-cfg.json';
const PANEL_CFG = GLib.get_home_dir() + '/.config/auto-cpufreq-panel-items.json';
const LANG_FILE = '/var/tmp/auto-cpufreq-lang.txt';

const TR = {
    "Русский":     {top5:"🔥 Топ-5 процессов (ЦП)", pwr:"Питание:", ac:"🔌 От сети", bat:"🔋 Батарея", opac:"💧 Прозрачность:", auto:"⚡ Авто (Auto)", eco:"🔋 Эко (Power Save)", perf:"🚀 Производительность", m_def:"⚡ По дефолту (Авто)", m_eco:"🍃 800 MHz (Эко)", m_std:"⚖️ 1400 MHz (Стандарт)", m_trb:"🚀 2300 MHz (Разгон)", open:"⚙️ Открыть auto-cpufreq", qt:"Режим ЦП", qh:"Профиль процессора", freq:"Частота ЦП:", use:"Загрузка ЦП:", temp:"Температура:", volt:"Напряжение:", watt:"Мощность:", load:"Средняя нагрузка:", up:"Время работы:"},
    "Українська":  {top5:"🔥 Топ-5 процесів (ЦП)", pwr:"Живлення:", ac:"🔌 Від мережі", bat:"🔋 Батарея", opac:"💧 Прозорість:", auto:"⚡ Авто (Auto)", eco:"🔋 Еко (Power Save)", perf:"🚀 Продуктивність", m_def:"⚡ За замовчуванням", m_eco:"🍃 800 MHz (Еко)", m_std:"⚖️ 1400 MHz (Стандарт)", m_trb:"🚀 2300 MHz (Розгін)", open:"⚙️ Відкрити auto-cpufreq", qt:"Режим ЦП", qh:"Профіль процесора", freq:"Частота ЦП:", use:"Завантаження ЦП:", temp:"Температура:", volt:"Напруга:", watt:"Потужність:", load:"Середнє навантаження:", up:"Час роботи:"},
    "English":     {top5:"🔥 Top 5 Processes (CPU)", pwr:"Power:", ac:"🔌 AC Power", bat:"🔋 Battery", opac:"💧 Opacity:", auto:"⚡ Auto", eco:"🔋 Eco (Power Save)", perf:"🚀 Performance", m_def:"⚡ Default (Auto)", m_eco:"🍃 800 MHz (Eco)", m_std:"⚖️ 1400 MHz (Standard)", m_trb:"🚀 2300 MHz (Overclock)", open:"⚙️ Open auto-cpufreq", qt:"CPU Mode", qh:"CPU Profile", freq:"CPU Frequency:", use:"CPU Usage:", temp:"Temperature:", volt:"CPU Voltage:", watt:"CPU Power:", load:"Load average:", up:"System Uptime:"},
    "Polski":      {top5:"🔥 Top 5 procesów (CPU)", pwr:"Zasilanie:", ac:"🔌 Zasilacz", bat:"🔋 Bateria", opac:"💧 Przezroczystość:", auto:"⚡ Auto", eco:"🔋 Eko (Oszczędzanie)", perf:"🚀 Wydajność", m_def:"⚡ Domyślnie (Auto)", m_eco:"🍃 800 MHz (Eko)", m_std:"⚖️ 1400 MHz (Standard)", m_trb:"🚀 2300 MHz (Podkręcanie)", open:"⚙️ Otwórz auto-cpufreq", qt:"Tryb CPU", qh:"Profil procesora", freq:"Częstotliwość:", use:"Użycie CPU:", temp:"Temperatura:", volt:"Napięcie:", watt:"Moc CPU:", load:"Średnie obciążenie:", up:"Czas pracy:"},
    "Deutsch":     {top5:"🔥 Top-5-Prozesse (CPU)", pwr:"Stromversorgung:", ac:"🔌 Netzteil", bat:"🔋 Akku", opac:"💧 Transparenz:", auto:"⚡ Auto", eco:"🔋 Öko (Energiesparen)", perf:"🚀 Leistung", m_def:"⚡ Standard (Auto)", m_eco:"🍃 800 MHz (Öko)", m_std:"⚖️ 1400 MHz (Standard)", m_trb:"🚀 2300 MHz (Übertaktung)", open:"⚙️ auto-cpufreq öffnen", qt:"CPU-Modus", qh:"Prozessorprofil", freq:"CPU-Frequenz:", use:"CPU-Auslastung:", temp:"Temperatur:", volt:"Spannung:", watt:"Leistung:", load:"Durchschnittslast:", up:"Betriebszeit:"},
    "Français":    {top5:"🔥 Top 5 des processus (CPU)", pwr:"Alimentation:", ac:"🔌 Secteur", bat:"🔋 Batterie", opac:"💧 Opacité:", auto:"⚡ Auto", eco:"🔋 Éco (Économie)", perf:"🚀 Performance", m_def:"⚡ Par défaut (Auto)", m_eco:"🍃 800 MHz (Éco)", m_std:"⚖️ 1400 MHz (Standard)", m_trb:"🚀 2300 MHz (Overclocking)", open:"⚙️ Ouvrir auto-cpufreq", qt:"Mode CPU", qh:"Profil processeur", freq:"Fréquence CPU:", use:"Utilisation CPU:", temp:"Température:", volt:"Tension:", watt:"Puissance:", load:"Charge moyenne:", up:"Disponibilité:"},
    "Español":     {top5:"🔥 Top 5 procesos (CPU)", pwr:"Alimentación:", ac:"🔌 Corriente AC", bat:"🔋 Batería", opac:"💧 Opacidad:", auto:"⚡ Auto", eco:"🔋 Eco (Ahorro)", perf:"🚀 Rendimiento", m_def:"⚡ Por defecto (Auto)", m_eco:"🍃 800 MHz (Eco)", m_std:"⚖️ 1400 MHz (Estándar)", m_trb:"🚀 2300 MHz (Overclock)", open:"⚙️ Abrir auto-cpufreq", qt:"Modo CPU", qh:"Perfil del procesador", freq:"Frecuencia CPU:", use:"Uso de CPU:", temp:"Temperatura:", volt:"Voltaje:", watt:"Potencia:", load:"Carga promedio:", up:"Tiempo activo:"},
    "Português":   {top5:"🔥 Top 5 processos (CPU)", pwr:"Alimentação:", ac:"🔌 Tomada AC", bat:"🔋 Bateria", opac:"💧 Opacidade:", auto:"⚡ Auto", eco:"🔋 Eco (Economia)", perf:"🚀 Desempenho", m_def:"⚡ Padrão (Auto)", m_eco:"🍃 800 MHz (Eco)", m_std:"⚖️ 1400 MHz (Padrão)", m_trb:"🚀 2300 MHz (Overclock)", open:"⚙️ Abrir auto-cpufreq", qt:"Modo CPU", qh:"Perfil do processador", freq:"Frequência CPU:", use:"Uso da CPU:", temp:"Temperatura:", volt:"Tensão:", watt:"Potência:", load:"Carga média:", up:"Tempo ativo:"},
    "Italiano":    {top5:"🔥 Top 5 processi (CPU)", pwr:"Alimentazione:", ac:"🔌 Rete AC", bat:"🔋 Batteria", opac:"💧 Opacità:", auto:"⚡ Auto", eco:"🔋 Eco (Risparmio)", perf:"🚀 Prestazioni", m_def:"⚡ Predefinito (Auto)", m_eco:"🍃 800 MHz (Eco)", m_std:"⚖️ 1400 MHz (Standard)", m_trb:"🚀 2300 MHz (Overclock)", open:"⚙️ Apri auto-cpufreq", qt:"Modalità CPU", qh:"Profilo processore", freq:"Frequenza CPU:", use:"Utilizzo CPU:", temp:"Temperatura:", volt:"Tensione:", watt:"Potenza:", load:"Carico medio:", up:"Tempo attività:"},
    "中文":        {top5:"🔥 CPU 占用前 5 进程", pwr:"电源状态:", ac:"🔌 交流电源", bat:"🔋 电池供电", opac:"💧 透明度:", auto:"⚡ 自动 (Auto)", eco:"🔋 节能 (Eco)", perf:"🚀 高性能 (Performance)", m_def:"⚡ 默认 (自动)", m_eco:"🍃 800 MHz (节能)", m_std:"⚖️ 1400 MHz (标准)", m_trb:"🚀 2300 MHz (超频)", open:"⚙️ 打开 auto-cpufreq", qt:"CPU 模式", qh:"处理器配置", freq:"处理器频率:", use:"CPU 占用:", temp:"温度:", volt:"核心电压:", watt:"功耗:", load:"平均负载:", up:"运行时间:"},
    "日本語":      {top5:"🔥 CPU 使用率トップ 5", pwr:"電源:", ac:"🔌 AC電源", bat:"🔋 バッテリー", opac:"💧 不透明度:", auto:"⚡ 自動 (Auto)", eco:"🔋 エコ (省電力)", perf:"🚀 パフォーマンス", m_def:"⚡ デフォルト (自動)", m_eco:"🍃 800 MHz (エコ)", m_std:"⚖️ 1400 MHz (標準)", m_trb:"🚀 2300 MHz (オーバークロック)", open:"⚙️ auto-cpufreq を開く", qt:"CPU モード", qh:"CPU プロファイル", freq:"CPU 周波数:", use:"CPU 使用率:", temp:"温度:", volt:"電圧:", watt:"消費電力:", load:"平均負荷:", up:"稼働時間:"}
};


function _detectDeviceFreqPresets() {
    try {
        let minK = 800000, maxK = 2400000, baseK = 0;
        let [okMin, bMin] = GLib.file_get_contents('/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_min_freq');
        if (okMin) minK = parseInt(new TextDecoder().decode(bMin).trim()) || minK;
        let [okMax, bMax] = GLib.file_get_contents('/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq');
        if (okMax) maxK = parseInt(new TextDecoder().decode(bMax).trim()) || maxK;
        let [okBase, bBase] = GLib.file_get_contents('/sys/devices/system/cpu/cpu0/cpufreq/base_frequency');
        if (okBase) baseK = parseInt(new TextDecoder().decode(bBase).trim()) || 0;

        let hwMin = Math.round(minK / 100000) * 100;
        let maxM = Math.max(1200, Math.round(maxK / 100000) * 100);
        let stdM = baseK > 0
            ? Math.round(baseK / 100000) * 100
            : Math.round((hwMin + (maxM - hwMin) * 0.30) / 100) * 100;
        stdM = Math.max(900, Math.min(maxM - 200, stdM));
        let ecoM = Math.max(800, Math.round((stdM * 0.75) / 100) * 100);
        if (ecoM >= stdM) ecoM = Math.max(800, stdM - 200);
        return { eco: ecoM, std: stdM, boost: maxM };
    } catch (e) {
        return { eco: 900, std: 1200, boost: 3400 };
    }
}

function _applyFreqLabels(rawDict) {
    let baseDict = Object.assign({}, rawDict || TR["English"]);
    let fp = _detectDeviceFreqPresets();
    if (baseDict.m_eco) baseDict.m_eco = baseDict.m_eco.replace("800", String(fp.eco));
    if (baseDict.m_std) baseDict.m_std = baseDict.m_std.replace("1400", String(fp.std));
    if (baseDict.m_trb) baseDict.m_trb = baseDict.m_trb.replace("2300", String(fp.boost));
    return baseDict;
}

function _getLangDict() {
    try {
        let [ok, b] = GLib.file_get_contents(LANG_FILE);
        if (ok) {
            let l = new TextDecoder().decode(b).trim();
            if (TR[l]) return _applyFreqLabels(TR[l]);
        }
    } catch (e) {}
    let sys = (GLib.get_language_names()[0] || 'en').toLowerCase();
    let lang = 'English';
    if (sys.startsWith('ru')) lang = 'Русский';
    else if (sys.startsWith('uk')) lang = 'Українська';
    else if (sys.startsWith('pl')) lang = 'Polski';
    else if (sys.startsWith('de')) lang = 'Deutsch';
    else if (sys.startsWith('fr')) lang = 'Français';
    else if (sys.startsWith('es')) lang = 'Español';
    else if (sys.startsWith('pt')) lang = 'Português';
    else if (sys.startsWith('it')) lang = 'Italiano';
    else if (sys.startsWith('zh')) lang = '中文';
    else if (sys.startsWith('ja')) lang = '日本語';
    return _applyFreqLabels(TR[lang]);
}

function _readJson(path, fallback) {
    try {
        let [ok, b] = GLib.file_get_contents(path);
        if (ok) return Object.assign({}, fallback, JSON.parse(new TextDecoder().decode(b)));
    } catch (e) {}
    return fallback;
}

function _isExpEnabled() {
    return Boolean(_readJson(EXP_FILE, {freq_control: false}).freq_control);
}

function _getModesList() {
    let d = _getLangDict();
    if (_isExpEnabled()) {
        return [{id:'default', label:d.m_def}, {id:'eco', label:d.m_eco}, {id:'std', label:d.m_std}, {id:'turbo', label:d.m_trb}];
    }
    return [{id:'default', label:d.auto}, {id:'powersave', label:d.eco}, {id:'performance', label:d.perf}];
}

function _applyMode(modeId) {
    try { GLib.spawn_command_line_async(`sudo /usr/local/bin/set-amd-freq ${modeId}`); } catch (e) {}
}

let _prevIdle = 0, _prevTot = 0;
function _readLiveHw() {
    let mhz = 1400, load = 12, temp = 45;
    try {
        let [ok, b] = GLib.file_get_contents('/proc/cpuinfo');
        if (ok) {
            let ms = new TextDecoder().decode(b).match(/cpu MHz\s*:\s*([0-9.]+)/g);
            if (ms && ms.length > 0) {
                let sum = ms.reduce((a, s) => a + parseFloat(s.split(':')[1]), 0);
                mhz = sum / ms.length;
            }
        }
    } catch (e) {}
    try {
        let [ok, b] = GLib.file_get_contents('/proc/stat');
        if (ok) {
            let nums = new TextDecoder().decode(b).split('\n')[0].trim().split(/\s+/).slice(1, 8).map(Number);
            if (nums.length >= 5) {
                let idle = nums[3] + nums[4];
                let tot = nums.reduce((a, v) => a + v, 0);
                if (_prevTot > 0 && tot > _prevTot) {
                    load = Math.max(1, Math.min(100, Math.round(100 * (1 - (idle - _prevIdle) / (tot - _prevTot)))));
                }
                _prevIdle = idle; _prevTot = tot;
            }
        }
    } catch (e) {}
    for (let i = 0; i < 8; i++) {
        let tp = `/sys/class/hwmon/hwmon${i}/temp1_input`;
        if (GLib.file_test(tp, GLib.FileTest.EXISTS)) {
            try {
                let [ok, b] = GLib.file_get_contents(tp);
                let v = parseInt(new TextDecoder().decode(b).trim());
                if (v > 1000 && v < 125000) {
                    temp = Math.round(v / 1000);
                    let np = `/sys/class/hwmon/hwmon${i}/name`;
                    let [okn, bn] = GLib.file_get_contents(np);
                    let nm = okn ? new TextDecoder().decode(bn).trim().toLowerCase() : '';
                    if (nm.includes('k10temp') || nm.includes('coretemp') || nm.includes('zenpower') || nm.includes('cpu')) break;
                }
            } catch (e) {}
        }
    }
    let volts = mhz <= 950 ? 0.91 : (mhz <= 1450 ? 1.08 : (mhz <= 1900 ? 1.20 : 1.32));
    let watts = 6.5 + 24.5 * (mhz / 1400.0) * Math.pow(volts / 1.08, 2) * (0.22 + 0.78 * (load / 100.0));
    return {mhz, load, temp, volts, watts};
}

function _getCpuModel() {
    try {
        let [ok, b] = GLib.file_get_contents('/proc/cpuinfo');
        if (ok) {
            let m = new TextDecoder().decode(b).match(/model name\s*:\s*(.+)/);
            if (m) return m[1].replace(/\(R\)|\(TM\)|APU with.*|Processor/gi, '').trim();
        }
    } catch (e) {}
    return 'CPU Monitor';
}

function _getLoadAndUptime() {
    let la = '0.00 0.00 0.00', up = '0h 0m';
    try { let [ok, b] = GLib.file_get_contents('/proc/loadavg'); if (ok) la = new TextDecoder().decode(b).trim().split(/\s+/).slice(0, 3).join(' '); } catch (e) {}
    try {
        let [ok, b] = GLib.file_get_contents('/proc/uptime');
        if (ok) {
            let sec = Math.floor(parseFloat(new TextDecoder().decode(b).split(/\s+/)[0]) || 0);
            up = `${Math.floor(sec/3600)}h ${Math.floor((sec%3600)/60)}m ${sec%60}s`;
        }
    } catch (e) {}
    return [la, up];
}

function _readPowerStatus() {
    let acOnline = null;
    for (let acName of ["ACAD", "AC", "AC0", "AC1", "ADP0", "ADP1"]) {
        let p = `/sys/class/power_supply/${acName}/online`;
        if (GLib.file_test(p, GLib.FileTest.EXISTS)) {
            try {
                let [ok, b] = GLib.file_get_contents(p);
                if (ok) {
                    acOnline = (new TextDecoder().decode(b).trim() === "1");
                    break;
                }
            } catch (e) {}
        }
    }

    let batCap = null;
    let batStatus = "";
    let hasBat = false;
    for (let batName of ["BAT0", "BAT1", "BAT2", "CMB0", "CMB1"]) {
        let base = `/sys/class/power_supply/${batName}`;
        if (GLib.file_test(base, GLib.FileTest.EXISTS)) {
            let presPath = `${base}/present`;
            if (GLib.file_test(presPath, GLib.FileTest.EXISTS)) {
                try {
                    let [okP, bP] = GLib.file_get_contents(presPath);
                    if (okP && new TextDecoder().decode(bP).trim() !== "1") continue;
                } catch (e) {}
            }
            hasBat = true;
            try {
                let [okC, bC] = GLib.file_get_contents(`${base}/capacity`);
                if (okC) batCap = parseInt(new TextDecoder().decode(bC).trim(), 10);
            } catch (e) {}
            try {
                let [okS, bS] = GLib.file_get_contents(`${base}/status`);
                if (okS) batStatus = new TextDecoder().decode(bS).trim();
            } catch (e) {}
            break;
        }
    }

    // Если батареи нет (стационарный ПК) — скрываем строку питания
    if (!hasBat) {
        return { hasBattery: false, text: "", color: "#34d399" };
    }

    let d = _getLangDict();
    let capStr = (batCap !== null && !isNaN(batCap)) ? `${batCap}%` : "";
    let onBattery = (acOnline === false) || (batStatus === "Discharging");
    if (onBattery) {
        let col = (batCap !== null && batCap <= 25) ? "#fb923c" : "#facc15";
        return { hasBattery: true, text: capStr ? `${d.bat} (${capStr})` : d.bat, color: col };
    }
    return { hasBattery: true, text: capStr ? `${d.ac} (${capStr})` : d.ac, color: "#34d399" };
}

const CpuQuickToggle = GObject.registerClass(
class CpuQuickToggle extends QuickSettings.QuickMenuToggle {
    _init() {
        let d = _getLangDict();
        super._init({title: d.qt, subtitle: 'Auto', iconName: 'utilities-system-monitor-symbolic', toggleMode: true});
        this.menu.setHeader('utilities-system-monitor-symbolic', d.qh);
        this._rebuildItems();
        this.connect('clicked', () => { _applyMode(this.checked ? 'performance' : 'default'); this.syncState(); });
    }
    _rebuildItems() {
        let d = _getLangDict();
        this.title = d.qt;
        this.menu.setHeader('utilities-system-monitor-symbolic', d.qh);
        this.menu.removeAll();
        this._items = {};
        this._lastExp = _isExpEnabled();
        this._lastLang = d.open;
        for (let m of _getModesList()) {
            let item = new PopupMenu.PopupMenuItem(m.label);
            item.connect('activate', () => { _applyMode(m.id); this.syncState(); });
            this.menu.addMenuItem(item);
            this._items[m.id] = item;
        }
    }
    syncState() {
        let d = _getLangDict();
        if (this._lastExp !== _isExpEnabled() || this._lastLang !== d.open) this._rebuildItems();
        let cur = 'default';
        try { let [ok, b] = GLib.file_get_contents(MODE_FILE); if (ok) cur = new TextDecoder().decode(b).trim() || 'default'; } catch (e) {}
        if (cur === 'auto') cur = 'default';
        this.checked = (cur !== 'default' && cur !== 'powersave');
        let activeItem = this._items[cur];
        this.subtitle = activeItem ? activeItem.label.get_text().replace(/^[^\s]+\s/, '') : 'Auto';
        for (let [k, it] of Object.entries(this._items)) it.setOrnament(k === cur ? PopupMenu.Ornament.DOT : PopupMenu.Ornament.NONE);
    }
});


let _cachedTopLines = [];
let _lastPsTick = 0;
function _refreshTopFromPs() {
    let now = GLib.get_monotonic_time();
    if (now - _lastPsTick < 1500000) return;
    _lastPsTick = now;
    try {
        let [ok, out] = GLib.spawn_command_line_sync("ps -eo comm,pcpu --sort=-pcpu --no-headers");
        if (ok && out) {
            let rawStr = new TextDecoder().decode(out);
            let resLines = [];
            for (let raw of rawStr.split(/\r?\n/)) {
                let line = raw.trim();
                if (!line) continue;
                let parts = line.split(/\s+/);
                if (parts.length < 2) continue;
                let pct = parts[parts.length - 1];
                let name = parts.slice(0, parts.length - 1).join(" ");
                if (name === "ps" || name === "gnome-shell") continue;
                resLines.push(`${name}|${pct}%`);
                if (resLines.length >= 5) break;
            }
            if (resLines.length > 0) _cachedTopLines = resLines;
        }
    } catch (e) {}
}

const CpuTopIndicator = GObject.registerClass(
class CpuTopIndicator extends PanelMenu.Button {
    _init(quickToggle) {
        super._init(0.5, 'auto-cpufreq Monitor');
        this._qt = quickToggle;
        this._histFreq = []; this._histTemp = []; this._histLoad = [];
        let d = _getLangDict();

        let box = new St.BoxLayout({style_class: 'panel-status-menu-box'});
        this._lbl = new St.Label({text: '1.40 GHz 48°C', y_align: Clutter.ActorAlign.CENTER, style: 'margin-right: 6px;'});
        this._lbl.clutter_text.set_ellipsize(0);
        box.add_child(this._lbl);

        this._miniCharts = new St.DrawingArea({width: 78, height: 22, y_align: Clutter.ActorAlign.CENTER});
        this._miniCharts.connect('repaint', area => this._drawMiniAll(area));
        box.add_child(this._miniCharts);
        this.add_child(box);

        let cardItem = new PopupMenu.PopupBaseMenuItem({reactive: false, can_focus: false});
        let cardBox = new St.BoxLayout({vertical: true, style: 'min-width: 270px; padding: 4px 6px; spacing: 6px;'});
        this._cardBox = cardBox;
        cardBox.add_child(new St.Label({text: 'auto-cpufreq', style: 'font-weight: bold; font-size: 13px; text-align: center;'}));
        let rPwr = new St.BoxLayout({style: "margin-top: 2px;"});
        this._rPwr = rPwr;
        let lkPwr = new St.Label({text: _getLangDict().pwr, x_expand: true});
        this._lkPwr = lkPwr;
        this._stPower = new St.Label({text: "🔌 От сети", style: "color: #34d399; font-weight: bold;"});
        rPwr.add_child(lkPwr);
        rPwr.add_child(this._stPower);
        cardBox.add_child(rPwr);
        cardBox.add_child(new St.Label({text: _getCpuModel(), style: 'font-size: 11px; color: #94a3b8; text-align: center; margin-bottom: 4px;'}));

        const _mkGraphRow = (title, colHex, drawFn) => {
            let row = new St.BoxLayout({vertical: true, style: 'spacing: 2px;'});
            let top = new St.BoxLayout();
            let lName = new St.Label({text: title, style: 'font-size: 11px; color: #cbd5e1;', x_expand: true});
            let lVal = new St.Label({text: '—', style: `font-size: 11px; font-weight: bold; color: ${colHex};`});
            top.add_child(lName); top.add_child(lVal);
            let da = new St.DrawingArea({width: 260, height: 34});
            da.connect('repaint', drawFn);
            row.add_child(top); row.add_child(da);
            cardBox.add_child(row);
            return [lName, lVal, da];
        };

        [this._lblFreqName, this._popFreqVal, this._popFreqDa] = _mkGraphRow(d.freq, '#38bdf8', a => this._drawBigGraph(a, this._histFreq, 700, 2400, 0.22, 0.74, 0.97));
        [this._lblLoadName, this._popLoadVal, this._popLoadDa] = _mkGraphRow(d.use,  '#34d399', a => this._drawBigGraph(a, this._histLoad, 0, 100,    0.20, 0.83, 0.60));
        [this._lblTempName, this._popTempVal, this._popTempDa] = _mkGraphRow(d.temp, '#fb923c', a => this._drawBigGraph(a, this._histTemp, 30, 90,    0.98, 0.57, 0.24));

        const _mkStatRow = (k, colHex) => {
            let r = new St.BoxLayout({style: 'margin-top: 2px;'});
            let lk = new St.Label({text: k, style: 'font-size: 11px; color: #94a3b8;', x_expand: true});
            let lv = new St.Label({text: '—', style: `font-size: 11px; font-weight: bold; color: ${colHex};`});
            r.add_child(lk); r.add_child(lv);
            cardBox.add_child(r);
            return [lk, lv];
        };

        [this._lkVolt, this._stVolt] = _mkStatRow(d.volt, '#fbbf24');
        [this._lkWatt, this._stWatt] = _mkStatRow(d.watt, '#f87171');
        this._lkLoad = new St.Label(); this._stLoad = new St.Label();
        [this._lkUp,   this._stUp]   = _mkStatRow(d.up,   '#e2e8f0');

        this._topTitle = new St.Label({ text: _getLangDict().top5, style: "font-weight: bold; color: #38bdf8; font-size: 12px; margin-top: 6px;" });
        this._topProcsBox = new St.BoxLayout({ vertical: true, style: "background-color: rgba(15,23,42,0.88); border: 1px solid rgba(56,189,248,0.35); border-radius: 8px; padding: 8px 10px; margin-top: 4px;" });
        this._topRows = [];
        for (let i = 0; i < 5; i++) {
            let rBox = new St.BoxLayout({ vertical: false, style: "margin-bottom: 3px;" });
            let lName = new St.Label({ text: "—", style: "color: #f1f5f9; font-size: 12px;", x_expand: true });
            let lPct = new St.Label({ text: "0.0%", style: "color: #34d399; font-weight: bold; font-size: 12px;" });
            rBox.add_child(lName);
            rBox.add_child(lPct);
            this._topProcsBox.add_child(rBox);
            this._topRows.push([lName, lPct]);
        }
        cardBox.add_child(this._topTitle);
        cardBox.add_child(this._topProcsBox);

        cardItem.add_child(cardBox);
        this.menu.addMenuItem(cardItem);
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._modesSection = new PopupMenu.PopupMenuSection();
        this.menu.addMenuItem(this._modesSection);
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._openItem = new PopupMenu.PopupMenuItem(d.open);
        this._openItem.connect('activate', () => {
            for (let b of ['/opt/auto-cpufreq-full/current/venv/bin/auto-cpufreq-full', '/opt/auto-cpufreq/current/venv/bin/auto-cpufreq-gtk']) {
                if (GLib.file_test(b, GLib.FileTest.EXISTS)) { try { GLib.spawn_command_line_async(b); } catch (e) {} break; }
            }
        });

        this._skinSubMenu = new PopupMenu.PopupSubMenuMenuItem("🎨");
        this._skinMenuItems = {};
        for (let name of SKIN_NAMES) {
            let sItem = new PopupMenu.PopupMenuItem(name);
            sItem.connect("activate", () => {
                _saveSkinName(name);
                this._applySkin(name);
                return Clutter.EVENT_STOP;
            });
            this._skinSubMenu.menu.addMenuItem(sItem);
            this._skinMenuItems[name] = sItem;
        }
        this._skinSubMenu.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        let initApp = _loadWidgetAppearance();
        this._alphaLabelItem = new PopupMenu.PopupBaseMenuItem({ reactive: false, can_focus: false });
        this._alphaLabel = new St.Label({ text: `${_getLangDict().opac} ${Math.round(initApp.alpha * 100)}%` });
        this._alphaLabelItem.add_child(this._alphaLabel);
        this._skinSubMenu.menu.addMenuItem(this._alphaLabelItem);

        let sliderItem = new PopupMenu.PopupBaseMenuItem({ activate: false });
        let initSliderVal = (initApp.alpha - 0.35) / 0.65;
        this._alphaSlider = new Slider.Slider(initSliderVal);
        this._alphaSlider.connect("notify::value", () => {
            let a = 0.35 + this._alphaSlider.value * 0.65;
            if (this._alphaLabel) this._alphaLabel.text = `${_getLangDict().opac} ${Math.round(a * 100)}%`;
            _saveWidgetAppearance(null, a);
            this._applySkin(this._currentSkin || _loadSavedSkinName(), a, true);
        });
        sliderItem.add_child(this._alphaSlider);
        this._skinSubMenu.menu.addMenuItem(sliderItem);

        this.menu.addMenuItem(this._skinSubMenu);
        this.menu.addMenuItem(this._openItem);


        this._rebuildModesMenu();
        this._timer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 1, () => { this._tick(); 

        let showTop = true;
        try {
            let pCfgPath = GLib.build_filenamev([GLib.get_home_dir(), ".config", "auto-cpufreq-panel-items.json"]);
            let [okP, bytesP] = GLib.file_get_contents(pCfgPath);
            if (okP) {
                let parsedP = JSON.parse(new TextDecoder().decode(bytesP));
                if (parsedP.show_top === false) showTop = false;
            }
        } catch (e) {}

        if (this._topTitle) this._topTitle.visible = showTop;
        if (this._topProcsBox) this._topProcsBox.visible = showTop;
        if (showTop && this._topRows) {
            try {
                let okT = false, bytesT = null;
                if (GLib.file_test("/dev/shm/auto-cpufreq-top.txt", GLib.FileTest.EXISTS)) {
                    try { [okT, bytesT] = GLib.file_get_contents("/dev/shm/auto-cpufreq-top.txt"); } catch (e) { okT = false; }
                }
                let linesT = [];
                if (okT && bytesT && bytesT.length > 0) {
                    linesT = new TextDecoder().decode(bytesT).trim().split(/\r?\n/);
                } else {
                    _refreshTopFromPs();
                    linesT = _cachedTopLines.slice();
                }
                if (linesT.length > 0) {
                    for (let i = 0; i < 5; i++) {
                        if (linesT[i] && linesT[i].includes("|")) {
                            let [pName, pVal] = linesT[i].split("|");
                            let numV = parseFloat(pVal) || 0;
                            let colV = numV >= 35 ? "#f87171" : (numV >= 12 ? "#fbbf24" : "#34d399");
                            this._topRows[i][0].text = pName;
                            this._topRows[i][1].text = pVal;
                            this._topRows[i][1].style = `color: ${colV}; font-weight: bold; font-size: 12px;`;
                        }
                    }
                }
            } catch (e) {}
        }

        return GLib.SOURCE_CONTINUE; });
        this._tick();
    }

    _drawSeries(cr, x0, w, h, data, minV, maxV, r, g, b, maxPts) {
        cr.setSourceRGBA(1, 1, 1, 0.08); cr.rectangle(x0, 1, w, h - 2); cr.fill();
        if (data.length < 2) return;
        let pts = data.slice(-maxPts);
        let step = w / Math.max(1, maxPts - 1);
        let startX = x0 + w - (pts.length - 1) * step;
        cr.moveTo(startX, h - 1);
        for (let i = 0; i < pts.length; i++) {
            let norm = Math.max(0.05, Math.min(1.0, (pts[i] - minV) / Math.max(1, maxV - minV)));
            cr.lineTo(startX + i * step, (h - 2) - norm * (h - 4));
        }
        cr.lineTo(startX + (pts.length - 1) * step, h - 1); cr.closePath();
        cr.setSourceRGBA(r, g, b, 0.28); cr.fillPreserve();
        cr.setSourceRGBA(r, g, b, 0.95); cr.setLineWidth(1.5); cr.stroke();
    }

    _drawMiniAll(area) {
        let cr = area.get_context(); let [w, h] = area.get_surface_size(); let gw = Math.floor((w - 6) / 3);
        this._drawSeries(cr, 0, gw, h, this._histFreq, 700, 2400, 0.22, 0.74, 0.97, 22);
        this._drawSeries(cr, gw + 3, gw, h, this._histTemp, 30, 90, 0.98, 0.57, 0.24, 22);
        this._drawSeries(cr, (gw + 3) * 2, gw, h, this._histLoad, 0, 100, 0.20, 0.83, 0.60, 22);
        cr.$dispose();
    }

    _drawBigGraph(area, data, minV, maxV, r, g, b) {
        let cr = area.get_context(); let [w, h] = area.get_surface_size();
        this._drawSeries(cr, 0, w, h, data, minV, maxV, r, g, b, 45);
        cr.$dispose();
    }

    _rebuildModesMenu() {
        let d = _getLangDict();
        this._lblFreqName.set_text(d.freq); this._lblLoadName.set_text(d.use); this._lblTempName.set_text(d.temp);
        this._lkVolt.set_text(d.volt); this._lkWatt.set_text(d.watt); this._lkLoad.set_text(d.load); this._lkUp.set_text(d.up);
        this._openItem.label.set_text(d.open);

        this._modesSection.removeAll(); this._modeItems = {};
        this._lastExp = _isExpEnabled(); this._lastLang = d.open;
        for (let m of _getModesList()) {
            let it = new PopupMenu.PopupMenuItem(m.label);
            it.connect('activate', () => { _applyMode(m.id); this._tick(); });
            this._modesSection.addMenuItem(it); this._modeItems[m.id] = it;
        }
    }


    _applySkin(skinName, customAlpha = null, force = false) {
        if (typeof WIDGET_SKINS === "undefined") return;
        if (!WIDGET_SKINS[skinName]) skinName = "Neon Cyan";
        let alpha = (typeof customAlpha === "number") ? customAlpha : _loadWidgetAppearance().alpha;
        if (!force && this._currentSkin === skinName && this._currentAlpha === alpha) return;
        this._currentSkin = skinName;
        this._currentAlpha = alpha;

        const s = WIDGET_SKINS[skinName];
        const isLight = (skinName === "Arctic Light");
        // Для Arctic Light держим минимальную плотность подложки 0.84, чтобы чёрный текст не превращался в серую кашу
        const bgAlpha = isLight ? Math.max(0.84, alpha) : alpha;
        const cardAlpha = isLight ? Math.max(0.92, alpha) : Math.min(1.0, alpha * 0.95);
        const mainText = isLight ? "#090d16" : s.text;
        const accentText = isLight ? "#0369a1" : s.accent;

        if (this.menu && this.menu.box) {
            this.menu.box.set_style(`background-color: ${_setRgbaAlpha(s.bg, bgAlpha)}; border: 1px solid ${s.border}; border-radius: 14px; color: ${mainText};`);
        }
        if (this._cardBox) {
            this._cardBox.set_style(`min-width: 270px; padding: 6px 8px; spacing: 6px; color: ${mainText};`);
            const walkLabels = (actor) => {
                if (!actor) return;
                if (actor instanceof St.Label) {
                    let st = (actor.get_style() || "").replace(/text-shadow:[^;]+;?/g, "");
                    let isMetric = ["#38bdf8", "#34d399", "#fb923c", "#facc15", "#f472b6", "#22d3ee", "#0369a1", "#047857", "#b45309"].some(c => st.includes(c));
                    if (!isMetric) {
                        actor.set_style(st + `; color: ${mainText};`);
                    } else if (isLight) {
                        let mColor = "#0369a1";
                        if (st.includes("#34d399") || st.includes("#047857")) mColor = "#047857";
                        if (st.includes("#fb923c") || st.includes("#b45309")) mColor = "#b45309";
                        actor.set_style(st + `; color: ${mColor}; font-weight: bold;`);
                    } else {
                        actor.set_style(st);
                    }
                }
                for (let child of actor.get_children()) walkLabels(child);
            };
            walkLabels(this._cardBox);
        }
        if (this._topProcsBox) {
            this._topProcsBox.set_style(`background-color: ${_setRgbaAlpha(s.card, cardAlpha)}; border: 1px solid ${s.border}; border-radius: 8px; padding: 8px 10px; margin-top: 4px; color: ${mainText};`);
            for (let row of this._topProcsBox.get_children()) {
                let kids = row.get_children();
                if (kids.length > 0 && kids[0] instanceof St.Label) {
                    kids[0].set_style(`color: ${mainText}; font-size: 12px; font-weight: 600;`);
                }
                if (kids.length > 1 && kids[1] instanceof St.Label) {
                    let pctColor = isLight ? "#047857" : "#34d399";
                    kids[1].set_style(`color: ${pctColor}; font-size: 12px; font-weight: bold;`);
                }
            }
        }
        if (this._modesSection) {
            for (let item of this._modesSection._getMenuItems()) {
                if (item.label) item.label.set_style(`color: ${mainText}; font-weight: 600;`);
            }
        }
        if (this._openItem && this._openItem.label) {
            this._openItem.label.set_style(`color: ${mainText}; font-weight: 600;`);
        }
        if (this._alphaLabel) {
            this._alphaLabel.text = `${_getLangDict().opac} ${Math.round(alpha * 100)}%`;
            this._alphaLabel.set_style(`color: ${mainText}; font-size: 12px; font-weight: 600;`);
        }
        if (this._skinSubMenu && this._skinSubMenu.label) {
            this._skinSubMenu.label.text = "🎨";
            this._skinSubMenu.label.set_style(`color: ${accentText}; font-weight: bold;`);
        }
        if (this._skinMenuItems) {
            for (let [name, item] of Object.entries(this._skinMenuItems)) {
                let active = (name === skinName);
                item.label.text = (active ? "● " : "   ") + name;
                item.label.set_style(active
                    ? `color: ${accentText}; font-weight: bold;`
                    : `color: ${mainText};`);
            }
        }
    }

    _tick() {
        let _app = _loadWidgetAppearance();
        this._applySkin(_app.theme, _app.alpha);
        if (this._lkPwr) this._lkPwr.text = _getLangDict().pwr;
        if (this._topProcsBox) {
            let prev = this._topProcsBox.get_previous_sibling();
            if (prev instanceof St.Label) prev.text = _getLangDict().top5;
        }
        if (this._top5Title) this._top5Title.text = _getLangDict().top5;
        if (this._stPower && this._rPwr) { let pw = _readPowerStatus(); this._rPwr.visible = pw.hasBattery; if (pw.hasBattery) { this._stPower.text = pw.text; this._stPower.set_style(`color: ${pw.color}; font-weight: bold;`); } }

        let d = _getLangDict();
        if (this._lastExp !== _isExpEnabled() || this._lastLang !== d.open) this._rebuildModesMenu();
        let pcfg = _readJson(PANEL_CFG, {enabled: true, freq: true, temp: true, watts: false, load: false, charts: true, pos: "center"});
        let isVis = (pcfg.enabled !== false);
        this.visible = isVis;
        if (this.container) this.container.visible = isVis;
        if (!isVis) return;

        // 1. Динамическая смена позиции виджета на верхней панели (left / center / right)
        let targetPos = pcfg.pos || "center";
        if (this._curPos && this._curPos !== targetPos) {
            this._curPos = targetPos;
            let boxMap = {left: Main.panel._leftBox, center: Main.panel._centerBox, right: Main.panel._rightBox};
            let targetBox = boxMap[targetPos] || Main.panel._centerBox;
            let parent = this.container.get_parent();
            if (parent && parent !== targetBox) {
                parent.remove_child(this.container);
                targetBox.insert_child_at_index(this.container, targetPos === "right" ? 0 : targetBox.get_n_children());
            }
        }

        let hw = _readLiveHw();
        this._histFreq.push(hw.mhz); this._histTemp.push(hw.temp); this._histLoad.push(hw.load);
        if (this._histFreq.length > 45) { this._histFreq.shift(); this._histTemp.shift(); this._histLoad.shift(); }

        // 2. Включение / отключение мини-графиков
        let showCharts = (pcfg.charts !== false);
        this._miniCharts.visible = showCharts;
        if (showCharts) this._miniCharts.queue_repaint();

        if (this.menu.isOpen) {
            this._popFreqVal.set_text(`${Math.round(hw.mhz)} MHz`);
            this._popLoadVal.set_text(`${hw.load}%`);
            this._popTempVal.set_text(`${hw.temp} °C`);
            this._stVolt.set_text(`${hw.volts.toFixed(2)} V`);
            this._stWatt.set_text(`${hw.watts.toFixed(1)} W`);
            let [la, up] = _getLoadAndUptime();
            this._stLoad.set_text(la); this._stUp.set_text(up);
            this._popFreqDa.queue_repaint(); this._popLoadDa.queue_repaint(); this._popTempDa.queue_repaint();
        }

        // 3. Честное отображение выбранных текстовых показателей (включая полное скрытие GHz)
        let out = [];
        if (pcfg.freq === true) out.push((hw.mhz / 1000.0).toFixed(2) + " GHz");
        if (pcfg.watts === true) out.push(hw.watts.toFixed(0) + "W");
        if (pcfg.load === true) out.push(hw.load + "%");
        if (pcfg.temp === true && hw.temp > 0) out.push(hw.temp + "°C");

        if (out.length > 0) {
            this._lbl.visible = true;
            this._lbl.set_text(out.join(" "));
            this._lbl.style = showCharts ? "margin-right: 6px;" : "margin-right: 0px;";
        } else {
            this._lbl.visible = false;
        }

        let cur = "default";
        try { let [ok, b] = GLib.file_get_contents(MODE_FILE); if (ok) cur = new TextDecoder().decode(b).trim() || "default"; } catch (e) {}
        if (cur === "auto") cur = "default";
        for (let [k, it] of Object.entries(this._modeItems)) it.setOrnament(k === cur ? PopupMenu.Ornament.DOT : PopupMenu.Ornament.NONE);
        if (this._qt) this._qt.syncState();
    }

    destroy() { if (this._timer) { GLib.source_remove(this._timer); this._timer = null; } super.destroy(); }
});

export default class AutoCpufreqModExtension extends Extension {
    enable() {
        this._qt = new CpuQuickToggle();
        this._qsIndicator = new QuickSettings.SystemIndicator();
        this._qsIndicator.quickSettingsItems.push(this._qt);
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._qsIndicator);

        let pcfg = _readJson(PANEL_CFG, {pos: "center"});
        let startPos = pcfg.pos || "center";
        this._topBtn = new CpuTopIndicator(this._qt);
        this._topBtn._curPos = startPos;
        Main.panel.addToStatusArea(this.uuid, this._topBtn, startPos === "right" ? 0 : 1, startPos);
    }
    disable() {
        if (this._topBtn) { this._topBtn.destroy(); this._topBtn = null; }
        if (this._qsIndicator) { this._qsIndicator.quickSettingsItems.forEach(i => i.destroy()); this._qsIndicator.destroy(); this._qsIndicator = null; this._qt = null; }
    }
}