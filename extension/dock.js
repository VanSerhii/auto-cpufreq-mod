// Brings the icon of the program to life while the pointer is over it: the
// gauge sweeps once and then shows the real load, and the chip glows with it.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as AppFavorites from 'resource:///org/gnome/shell/ui/appFavorites.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {drawIcon} from './art.js';

const APP = 'io.github.VanSerhii.AutoCpufreqMod.desktop';
const SWEEP_MS = 1300;

/** Every icon of our program: Ubuntu Dock, the dash and the app grid. */
function* icons(actor) {
    if (actor.app?.get_id?.() === APP && actor.icon?.icon && actor._iconContainer)
        yield actor;
    else
        for (const child of actor.get_children())
            yield* icons(child);
}

export class LiveIcon {
    constructor(getSample) {
        this._getSample = getSample;
        this._known = new Map();
        const again = () => this._searchLater();
        Shell.AppSystem.get_default().connectObject(
            'installed-changed', again,
            'app-state-changed', (_system, app) => app.get_id() === APP && again(), this);
        AppFavorites.getAppFavorites().connectObject('changed', again, this);
        Main.layoutManager.connectObject(
            'monitors-changed', again, 'startup-complete', again, this);
        Main.overview.connectObject('shown', again, this);
        again();
    }

    // The dock builds its icons a moment after the change.
    _searchLater() {
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = GLib.timeout_add(GLib.PRIORITY_LOW, 700, () => {
            this._timer = null;
            for (const icon of icons(Main.layoutManager.uiGroup))
                this._attach(icon);
            return GLib.SOURCE_REMOVE;
        });
    }

    _attach(icon) {
        if (this._known.has(icon))
            return;
        this._known.set(icon, null);
        icon.connectObject(
            'notify::hover', () => icon.hover ? this._start(icon) : this._stop(icon),
            'destroy', () => {
                this._known.get(icon)?.stop();
                this._known.delete(icon);
            }, this);
    }

    _start(icon) {
        if (this._known.get(icon) || !St.Settings.get().enable_animations)
            return;
        const size = icon.icon.iconSize;
        const area = new St.DrawingArea({
            width: size, height: size, reactive: false,
            x_align: Clutter.ActorAlign.CENTER, y_align: Clutter.ActorAlign.CENTER});
        icon._iconContainer.add_child(area);
        const timeline = new Clutter.Timeline({
            actor: area, duration: SWEEP_MS, repeat_count: -1});
        let first = true;
        timeline.connect('completed', () => (first = false));
        timeline.connect('new-frame', () => area.queue_repaint());
        area.connect('repaint', () => {
            const cr = area.get_context();
            drawIcon(cr, area, timeline.get_progress(), first, this._getSample()?.load ?? 0);
            cr.$dispose();
        });
        const picture = icon.icon.icon;
        picture.set_pivot_point(0.5, 0.5);
        area.set_pivot_point(0.5, 0.5);
        for (const actor of [picture, area]) {
            actor.ease({
                scale_x: 1.1, scale_y: 1.1, duration: 260,
                mode: Clutter.AnimationMode.EASE_OUT_BACK});
        }
        timeline.start();
        this._known.set(icon, {
            stop: () => {
                timeline.stop();
                area.destroy();
            },
            area, picture,
        });
    }

    _stop(icon) {
        const live = this._known.get(icon);
        if (!live)
            return;
        this._known.set(icon, null);
        live.picture.ease({scale_x: 1, scale_y: 1, duration: 200});
        live.area.ease({
            scale_x: 1, scale_y: 1, opacity: 0, duration: 200,
            onStopped: () => live.stop()});
    }

    destroy() {
        if (this._timer)
            GLib.source_remove(this._timer);
        for (const object of [Shell.AppSystem.get_default(),
            AppFavorites.getAppFavorites(), Main.layoutManager, Main.overview])
            object.disconnectObject(this);
        for (const [icon, live] of this._known) {
            icon.disconnectObject(this);
            live?.picture.remove_all_transitions();
            live?.picture.set_scale(1, 1);
            live?.stop();
        }
        this._known.clear();
    }
}
