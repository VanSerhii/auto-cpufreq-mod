import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import * as QuickSettings from 'resource:///org/gnome/shell/ui/quickSettings.js';

import {barCount, drawBar, drawBattery, drawChip, drawCoreBars, drawTrace, warmth} from './art.js';
import {batteryOf, speedShare} from './cores.js';
import {LiveIcon} from './dock.js';
import {Service} from './service.js';
import {setLanguage, translate as _} from './words.js';

const REFRESH_SECONDS = 2;
const DEFAULTS = {
    panel: true, panel_freq: true, panel_temp: true, panel_power: false, panel_load: false,
    panel_battery: false,
    panel_position: 'right', widget_opacity: 100, language: 'system',
};
const ICONS = {
    'auto': 'acfm-auto-symbolic',
    'power-saver': 'power-profile-power-saver-symbolic',
    'balanced': 'power-profile-balanced-symbolic',
    'performance': 'power-profile-performance-symbolic',
};

function modeName(mode) {
    return {
        'auto': _('Automatic'),
        'power-saver': _('Power Saver'),
        'balanced': _('Balanced'),
        'performance': _('Performance'),
    }[mode] ?? mode;
}

/** The mode in words, or what is in force instead of it. */
function modeText(mode, asked) {
    return !asked ? modeName(mode) : asked.low ? _('Battery is low') : modeName(asked.mode);
}

function readings(snapshot) {
    const {sample} = snapshot;
    const speeds = Object.values(sample.core_khz);
    return {
        freq: speeds.length
            ? speeds.reduce((sum, khz) => sum + khz, 0) / speeds.length / 1e6 : null,
        temp: sample.temperature,
        power: sample.power,
        load: sample.load,
    };
}

const FORMATS = {
    freq: value => `${value.toFixed(1)} ${_('GHz')}`,
    temp: value => `${Math.round(value)} °C`,
    power: value => `${value.toFixed(value < 10 ? 1 : 0)} ${_('W')}`,
    load: value => `${Math.round(value)} %`,
};

function duration(seconds) {
    const minutes = Math.max(1, Math.round(seconds / 60));
    if (minutes < 60)
        return _('{minutes} min').replace('{minutes}', minutes);
    if (minutes >= 6000)
        return _('over 100 h');
    return _('{hours} h {minutes} min').replace('{hours}', Math.floor(minutes / 60))
        .replace('{minutes}', minutes % 60);
}

/** The service watches, the widget tells: also while the window is closed. */
function warn({kind, value, usual, program}) {
    const degrees = `${Math.round(value)} °C`;
    if (kind === 'hot') {
        Main.notify(_('The processor is very hot'),
            _('{value}. Check that air can get in and out.').replace('{value}', degrees));
    } else if (kind === 'fan') {
        Main.notify(_('The fan has stopped'),
            _('The processor is at {value} and the fan does not turn.')
                .replace('{value}', degrees));
    } else if (kind === 'drain') {
        const name = program && (Shell.AppSystem.get_default()
            .lookup_app(`${program}.desktop`)?.get_name() ?? program);
        const text = _('{now} instead of the usual {usual}.')
            .replace('{now}', FORMATS.power(value)).replace('{usual}', FORMATS.power(usual));
        Main.notify(_('The battery drains unusually fast'), name
            ? `${text} ${_('Most of it goes to {name}.').replace('{name}', name)}` : text);
    }
}

function openWindow() {
    Shell.AppSystem.get_default()
        .lookup_app('io.github.VanSerhii.AutoCpufreqMod.desktop')?.activate();
}

/** The four modes as menu items, with a mark at the current one. */
class ModeItems {
    constructor(menu, service) {
        this._items = {};
        for (const mode of Object.keys(ICONS)) {
            const item = new PopupMenu.PopupImageMenuItem(modeName(mode), ICONS[mode]);
            item.connect('activate', () => service.setMode(mode));
            menu.addMenuItem(item);
            this._items[mode] = item;
        }
    }

    show(current) {
        for (const [mode, item] of Object.entries(this._items)) {
            item.setOrnament(mode === current
                ? PopupMenu.Ornament.CHECK : PopupMenu.Ornament.NONE);
        }
    }
}

/** Four round buttons in one bar. The chosen one is filled. */
const ModeBar = GObject.registerClass(
class AcfmModeBar extends St.BoxLayout {
    _init(service) {
        super._init({style_class: 'acfm-modes', x_expand: true});
        this._buttons = {};
        for (const mode of Object.keys(ICONS)) {
            const button = new St.Button({
                style_class: 'acfm-mode', x_expand: true, can_focus: true,
                accessible_name: modeName(mode),
                child: new St.Icon({icon_name: ICONS[mode], icon_size: 18}),
            });
            button.connect('clicked', () => service.setMode(mode));
            this.add_child(button);
            this._buttons[mode] = button;
        }
    }

    show_mode(current) {
        for (const [mode, button] of Object.entries(this._buttons)) {
            if (mode === current)
                button.add_style_pseudo_class('checked');
            else
                button.remove_style_pseudo_class('checked');
        }
    }
});

/** A number with its name and a thin bar below. */
const Metric = GObject.registerClass(
class AcfmMetric extends St.BoxLayout {
    _init(title, thermal) {
        super._init({
            orientation: Clutter.Orientation.VERTICAL, x_expand: true,
            style_class: 'acfm-metric'});
        const line = new St.BoxLayout({x_expand: true});
        line.add_child(new St.Label({
            text: title, x_expand: true, style_class: 'acfm-name',
            y_align: Clutter.ActorAlign.CENTER}));
        this._value = new St.Label({style_class: 'acfm-value'});
        line.add_child(this._value);
        this.add_child(line);
        this._part = 0;
        this._bar = new St.DrawingArea({
            height: 5, x_expand: true, style_class: 'acfm-accent'});
        this._bar.connect('repaint', area => {
            const cr = area.get_context();
            drawBar(cr, area, this._part, thermal);
            cr.$dispose();
        });
        this.add_child(this._bar);
    }

    update(text, part) {
        this.visible = text !== '';
        this._value.text = text;
        this._part = Math.max(0, Math.min(1, part));
        this._bar.queue_repaint();
    }
});

const PanelButton = GObject.registerClass(
class AcfmPanelButton extends PanelMenu.Button {
    _init(service) {
        super._init(0.5, 'auto-cpufreq mod');
        this._sample = null;
        this._facts = {kinds: {}, temp_critical: 100, power_scale: 65, max_khz: 1};
        this._history = [];

        const box = new St.BoxLayout({style_class: 'panel-status-menu-box'});
        this._cores = new St.DrawingArea({
            width: 22, height: 16, y_align: Clutter.ActorAlign.CENTER,
            style: 'margin-right: 7px;'});
        this._cores.connect('repaint', area => {
            const cr = area.get_context();
            drawCoreBars(cr, area, this._sample, this._facts);
            cr.$dispose();
        });
        this._label = new St.Label({
            y_align: Clutter.ActorAlign.CENTER, style: 'font-feature-settings: "tnum";'});
        box.add_child(this._cores);
        box.add_child(this._label);
        this.add_child(box);

        const card = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL, style_class: 'acfm-card'});
        const top = new St.BoxLayout({style: 'spacing: 20px;'});
        this._chip = new St.DrawingArea({
            width: 148, height: 148, y_align: Clutter.ActorAlign.CENTER});
        this._chip.connect('repaint', area => {
            const cr = area.get_context();
            drawChip(cr, area, this._sample, this._facts);
            cr.$dispose();
        });
        top.add_child(this._chip);
        const column = new St.BoxLayout({
            orientation: Clutter.Orientation.VERTICAL, x_expand: true,
            y_align: Clutter.ActorAlign.CENTER, style: 'spacing: 11px;'});
        this._metrics = {
            temp: new Metric(_('Temperature'), true),
            freq: new Metric(_('Frequency'), false),
            power: new Metric(_('Power draw'), false),
            load: new Metric(_('Load'), false),
        };
        Object.values(this._metrics).forEach(metric => column.add_child(metric));
        top.add_child(column);
        card.add_child(top);

        this._battery = null;
        this._batteryRow = new St.BoxLayout({style: 'spacing: 12px;', visible: false});
        this._batteryPicture = new St.DrawingArea({
            width: 52, height: 24, y_align: Clutter.ActorAlign.CENTER});
        this._batteryPicture.connect('repaint', area => {
            const cr = area.get_context();
            drawBattery(cr, area, this._battery);
            cr.$dispose();
        });
        this._batteryLevel = new St.Label({
            style_class: 'acfm-value', y_align: Clutter.ActorAlign.CENTER});
        this._batteryText = new St.Label({
            style_class: 'acfm-name', x_expand: true, y_align: Clutter.ActorAlign.CENTER,
            x_align: Clutter.ActorAlign.END});
        for (const part of [this._batteryPicture, this._batteryLevel, this._batteryText])
            this._batteryRow.add_child(part);
        card.add_child(this._batteryRow);

        this._trace = new St.DrawingArea({
            height: 176, x_expand: true, style_class: 'acfm-accent'});
        this._trace.connect('repaint', area => {
            const cr = area.get_context();
            drawTrace(cr, area, this._history, this._facts);
            cr.$dispose();
        });
        card.add_child(this._trace);

        this._bar = new ModeBar(service);
        card.add_child(this._bar);
        this._mode = new St.Label({
            style_class: 'acfm-name', x_align: Clutter.ActorAlign.CENTER});
        card.add_child(this._mode);
        const section = new PopupMenu.PopupMenuSection();
        section.box.add_child(card);
        this.menu.addMenuItem(section);
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this.menu.addAction(_('Open auto-cpufreq mod'), openWindow);
    }

    get sample() {
        return this._sample;
    }

    get history() {
        return this._history;
    }

    setFacts(facts, history) {
        this._facts = {...this._facts, ...facts};
        if (history) // Only once after connecting; then it grows by itself.
            this._history = history;
    }

    /** Left: after the other items. Center: after the clock. Right: first. */
    place(position) {
        if (position === this._position)
            return;
        this._position = position;
        const {_leftBox, _centerBox, _rightBox} = Main.panel;
        const target = {left: _leftBox, center: _centerBox}[position] ?? _rightBox;
        this.container.get_parent()?.remove_child(this.container);
        target.insert_child_at_index(
            this.container, target === _rightBox ? 0 : target.get_n_children());
    }

    /** Only the background fades, so that numbers and drawings stay clear. */
    setOpacity(percent) {
        const box = this.menu.box;
        box.set_style(null); // Read the colour of the theme, not our own.
        if (!(percent < 100))
            return;
        const color = box.get_theme_node().get_background_color();
        const alpha = Math.max(0.4, percent / 100);
        box.set_style(`background-color: rgba(${color.red}, ${color.green}, ${
            color.blue}, ${alpha.toFixed(2)});`);
    }

    showMode(mode, asked) {
        this._mode.text = modeText(mode, asked);
        this._bar.show_mode(mode);
    }

    showSnapshot(snapshot, prefs) {
        this._sample = snapshot.sample;
        this._facts = {...this._facts, ...snapshot.power};
        this._cores.width = Math.max(11, 5.5 * barCount(this._sample, this._facts));
        const values = readings(snapshot);
        const time = snapshot.sample.time;
        if (!this._history.length || time > this._history.at(-1).time) {
            this._history.push({time, temperature: values.temp, load: values.load});
            if (this._history.length > 95)
                this._history.shift();
        }
        const facts = this._facts;
        const parts = {
            temp: warmth(values.temp ?? 0, facts.temp_critical ?? 100),
            freq: speedShare((values.freq ?? 0) * 1e6, facts),
            power: (values.power ?? 0) / (facts.power_scale ?? 65),
            load: (values.load ?? 0) / 100,
        };
        const texts = [];
        for (const name of ['freq', 'temp', 'power', 'load']) {
            const value = values[name];
            const text = value === null ? '' : FORMATS[name](value);
            this._metrics[name].update(text, parts[name]);
            if (text && prefs[`panel_${name}`])
                texts.push(text);
        }
        this._showBattery(batteryOf(snapshot.sample.batteries));
        if (this._battery && prefs.panel_battery)
            texts.push(`${Math.round(this._battery.percent)} %`);
        this._label.text = texts.join('  ');
        this._label.visible = texts.length > 0;
        this._cores.queue_repaint();
        if (this.menu.isOpen) {
            this._chip.queue_repaint();
            this._trace.queue_repaint();
            this._batteryPicture.queue_repaint();
        }
    }

    _showBattery(battery) {
        this._battery = battery;
        this._batteryRow.visible = battery !== null;
        if (!battery)
            return;
        const {percent, watts, charging, seconds} = battery;
        this._batteryLevel.text = `${Math.round(percent)} %`;
        const parts = watts > 0.05 ? [FORMATS.power(watts)] : [_('On mains power')];
        if (seconds) {
            parts.push((charging ? _('full in {time}') : _('{time} left'))
                .replace('{time}', duration(seconds)));
        }
        this._batteryText.text = parts.join(', ');
    }
});

const ModeToggle = GObject.registerClass(
class AcfmModeToggle extends QuickSettings.QuickMenuToggle {
    _init(service) {
        super._init({title: _('Processor'), iconName: ICONS.auto, toggleMode: false});
        this._mode = 'auto';
        this._last = 'power-saver';
        this.menu.setHeader('acfm-processor-symbolic', _('Processor'));
        this._modes = new ModeItems(this.menu, service);
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this.menu.addAction(_('Open auto-cpufreq mod'), openWindow);
        // A click switches between Automatic and the mode used last.
        this.connect('clicked', () => service.setMode(
            this._mode === 'auto' ? this._last : 'auto'));
    }

    showMode(mode, asked) {
        this._mode = mode;
        if (mode !== 'auto')
            this._last = mode;
        this.checked = mode !== 'auto';
        this.subtitle = modeText(mode, asked);
        this.iconName = ICONS[asked?.mode ?? mode] ?? ICONS.auto;
        this._modes.show(mode);
    }
});

/** The tile of GNOME for the same modes. It would stand there twice, because our service
 *  also answers for the power mode in the settings of the desktop. */
class DoubleTile {
    constructor() {
        this._parts = null;
        this._watches = [];
        this._hidden = false;
        this._wait = null;
    }

    /** Not at once: GNOME builds its tiles a little later than the extensions start. */
    _find() {
        const indicator = Main.panel.statusArea.quickSettings._powerProfiles;
        if (this._parts || !indicator)
            return;
        this._parts = [indicator, ...indicator.quickSettingsItems];
        // GNOME shows them again with every change of the mode.
        this._watches = this._parts.map(part => [part, part.connect('notify::visible', () => {
            if (this._hidden && part.visible)
                part.visible = false;
        })]);
    }

    hide(wanted) {
        this._hidden = wanted;
        this._find();
        if (!this._parts) {
            this._wait ??= GLib.timeout_add_seconds(GLib.PRIORITY_LOW, 1, () => {
                this._find();
                if (!this._parts)
                    return GLib.SOURCE_CONTINUE;
                this._wait = null;
                this.hide(this._hidden);
                return GLib.SOURCE_REMOVE;
            });
        } else if (wanted) {
            this._parts.forEach(part => (part.visible = false));
        } else {
            this._show();
        }
    }

    _show() {
        const [indicator, ...tiles] = this._parts ?? [];
        tiles.forEach(tile => tile._sync?.());
        indicator?._syncIndicatorsVisible?.();
    }

    destroy() {
        if (this._wait)
            GLib.source_remove(this._wait);
        this._wait = null;
        this._watches.forEach(([part, id]) => part.disconnect(id));
        this._show();
        this._parts = null;
    }
}

export default class AutoCpufreqExtension extends Extension {
    enable() {
        this._prefs = {...DEFAULTS};
        this._service = new Service(() => this._update(), warn);
        this._double = new DoubleTile();
        this._build();
        this._icon = new LiveIcon(() => this._button?.sample);

        // The window of the program stores what the user wants to see here.
        this._file = Gio.File.new_for_path(GLib.build_filenamev(
            [GLib.get_user_config_dir(), 'auto-cpufreq-mod', 'ui.json']));
        this._monitor = this._file.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, null);
        this._monitor.connect('changed', () => this._readPrefs());
        this._readPrefs();
    }

    /** The texts are read here, so another language builds everything again. */
    _build() {
        this._language = this._prefs.language;
        setLanguage(this._language);
        this._button = new PanelButton(this._service);
        this._button.visible = false;
        this._button.menu.connect('open-state-changed', (_menu, open) => {
            if (!open)
                return;
            // Here, because light and dark style may have changed since.
            this._button.setOpacity(this._prefs.widget_opacity);
            this._refresh();
        });
        Main.panel.addToStatusArea(this.uuid, this._button);

        this._indicator = new QuickSettings.SystemIndicator();
        this._toggle = new ModeToggle(this._service);
        this._toggle.visible = false;
        this._indicator.quickSettingsItems.push(this._toggle);
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);
    }

    _clear() {
        this._button.destroy();
        this._button = null;
        this._indicator.quickSettingsItems.forEach(item => item.destroy());
        this._indicator.destroy();
        this._indicator = null;
        this._toggle = null;
    }

    _readPrefs() {
        this._file.load_contents_async(null, (file, result) => {
            let saved = {};
            try {
                const [, bytes] = file.load_contents_finish(result);
                saved = JSON.parse(new TextDecoder().decode(bytes));
            } catch {
                // No file yet, or it is being replaced: keep the defaults.
            }
            if (!this._service)
                return; // Switched off in the meantime.
            this._prefs = {...DEFAULTS, ...saved};
            if (this._prefs.language !== this._language) {
                const history = this._button.history;
                this._clear();
                this._build();
                this._button.setFacts({}, history);
            }
            this._update();
        });
    }

    _update() {
        if (!this._button)
            return;
        const settings = this._service.settings;
        this._button.place(this._prefs.panel_position);
        if (this._button.menu.isOpen)
            this._button.setOpacity(this._prefs.widget_opacity);
        this._button.visible = settings !== null && this._prefs.panel;
        this._toggle.visible = settings !== null;
        this._double.hide(settings !== null);
        if (settings) {
            this._button.setFacts(this._service.facts, this._service.takeHistory());
            this._button.showMode(settings.mode, this._service.asked);
            this._toggle.showMode(settings.mode, this._service.asked);
        }
        this._setTimer(this._button.visible);
        if (this._button.visible)
            this._refresh();
    }

    _setTimer(wanted) {
        if (wanted && !this._timer) {
            this._timer = GLib.timeout_add_seconds(
                GLib.PRIORITY_LOW, REFRESH_SECONDS, () => {
                    this._refresh();
                    return GLib.SOURCE_CONTINUE;
                });
        } else if (!wanted && this._timer) {
            GLib.source_remove(this._timer);
            this._timer = null;
        }
    }

    async _refresh() {
        const snapshot = await this._service.snapshot();
        if (snapshot && this._button)
            this._button.showSnapshot(snapshot, this._prefs);
    }

    disable() {
        this._icon.destroy();
        this._icon = null;
        this._setTimer(false);
        this._monitor.cancel();
        this._monitor = null;
        this._file = null;
        this._service.destroy();
        this._service = null;
        this._double.destroy();
        this._double = null;
        this._clear();
        this._prefs = null;
    }
}
