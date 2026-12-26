// Connection to the system service. Every call is asynchronous, because this
// code runs inside the desktop itself and must never make it wait.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const APP_ID = 'io.github.VanSerhii.AutoCpufreqMod';
const NAME = `${APP_ID}.Daemon`;
const PATH = '/io/github/VanSerhii/AutoCpufreqMod';
const INTERFACE = `${APP_ID}1`;

export class Service {
    constructor(onChange, onWarning) {
        this.settings = null;
        this.facts = {};
        this.asked = null; // What goes before the chosen mode, for example a low battery
        this._history = null;
        this._busy = false;
        this._cancellable = new Gio.Cancellable();
        this._watch = Gio.DBus.system.watch_name(
            NAME, Gio.BusNameWatcherFlags.NONE,
            async () => {
                const [facts, history, settings] = await Promise.all(
                    ['GetCapabilities', 'GetHistory', 'GetSettings'].map(
                        method => this._get(method)));
                this.facts = facts ?? {};
                this._history = history;
                this.settings = settings;
                this._lookWhoAsks(onChange);
                onChange();
            },
            () => {
                this.settings = null;
                onChange();
            });
        this._signal = Gio.DBus.system.signal_subscribe(
            NAME, INTERFACE, 'SettingsChanged', PATH, null, Gio.DBusSignalFlags.NONE,
            (_c, _s, _p, _i, _n, params) => {
                this.settings = JSON.parse(params.deepUnpack()[0]);
                onChange();
            });
        // The service sends this whenever another mode comes into force.
        this._modes = Gio.DBus.system.signal_subscribe(
            NAME, 'org.freedesktop.DBus.Properties', 'PropertiesChanged',
            '/org/freedesktop/UPower/PowerProfiles', null, Gio.DBusSignalFlags.NONE,
            () => this._lookWhoAsks(onChange));
        this._warnings = Gio.DBus.system.signal_subscribe(
            NAME, INTERFACE, 'Warning', PATH, null, Gio.DBusSignalFlags.NONE,
            (_c, _s, _p, _i, _n, params) => onWarning(JSON.parse(params.deepUnpack()[0])));
    }

    async _get(method) {
        try {
            const reply = await this._call(method, null);
            return JSON.parse(reply.deepUnpack()[0]);
        } catch {
            return null; // The service has just stopped, or we are closing.
        }
    }

    async _lookWhoAsks(onChange) {
        const now = await this._get('GetSnapshot');
        if (!now || this._cancellable.is_cancelled())
            return;
        this.asked = ['low', 'hold'].includes(now.reason)
            ? {mode: now.profile, low: now.reason === 'low'} : null;
        onChange();
    }

    takeHistory() {
        const history = this._history;
        this._history = null;
        return history;
    }

    _call(method, params) {
        return new Promise((resolve, reject) => {
            Gio.DBus.system.call(
                NAME, PATH, INTERFACE, method, params, null,
                Gio.DBusCallFlags.NO_AUTO_START |
                Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION,
                method === 'SetMode' ? 130000 : 3000, this._cancellable,
                (connection, result) => {
                    try {
                        resolve(connection.call_finish(result));
                    } catch (error) {
                        reject(error);
                    }
                });
        });
    }

    async snapshot() {
        if (this._busy || !this.settings)
            return null;
        this._busy = true;
        const value = await this._get('GetSnapshot');
        this._busy = false;
        return value;
    }

    async setMode(mode) {
        try {
            await this._call('SetMode', new GLib.Variant('(s)', [mode]));
        } catch (error) {
            if (!this._cancellable.is_cancelled())
                console.warn(`auto-cpufreq mod: ${error.message}`);
        }
    }

    destroy() {
        this._cancellable.cancel();
        Gio.DBus.system.unwatch_name(this._watch);
        Gio.DBus.system.signal_unsubscribe(this._signal);
        Gio.DBus.system.signal_unsubscribe(this._modes);
        Gio.DBus.system.signal_unsubscribe(this._warnings);
    }
}
