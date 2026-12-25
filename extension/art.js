// Drawings of the widget. The colours match the main window: the scale of a
// thermal camera, which always means heat or load.
import Cairo from 'cairo';
import PangoCairo from 'gi://PangoCairo';

import {coresOf, layoutOf} from './cores.js';
import {translate as _} from './words.js';

const HEAT = [
    [0.00, 0x22, 0x1c, 0x5c], [0.22, 0x5c, 0x23, 0x91], [0.45, 0xb9, 0x2d, 0x74],
    [0.68, 0xee, 0x6a, 0x35], [0.86, 0xfb, 0xab, 0x3c], [1.00, 0xff, 0xe0, 0x7a],
];
const COLD = 25;

export function heat(value) {
    const v = Math.max(0, Math.min(1, value));
    const next = Math.max(1, HEAT.findIndex(([at]) => v <= at));
    const [low, high] = [HEAT[next - 1], HEAT[next]];
    const part = (v - low[0]) / (high[0] - low[0]);
    return [1, 2, 3].map(i => (low[i] + (high[i] - low[i]) * part) / 255);
}

export function warmth(temperature, hot) {
    return Math.max(0, Math.min(1, (temperature - COLD) / Math.max(10, hot - COLD)));
}

function heatGradient(x0, y0, x1, y1, from = 0.2, alpha = () => 1) {
    const gradient = new Cairo.LinearGradient(x0, y0, x1, y1);
    for (let i = 0; i <= 8; i++)
        gradient.addColorStopRGBA(i / 8, ...heat(from + (1 - from) * i / 8), alpha(i / 8));
    return gradient;
}

function rounded(cr, x, y, width, height, radius) {
    const r = Math.min(radius, width / 2, height / 2);
    cr.newSubPath();
    cr.arc(x + width - r, y + r, r, -Math.PI / 2, 0);
    cr.arc(x + width - r, y + height - r, r, 0, Math.PI / 2);
    cr.arc(x + r, y + height - r, r, Math.PI / 2, Math.PI);
    cr.arc(x + r, y + r, r, Math.PI, 1.5 * Math.PI);
    cr.closePath();
}

function ink(area) {
    const color = area.get_theme_node().get_foreground_color();
    return [color.red / 255, color.green / 255, color.blue / 255];
}

/** A battery that is filled up to its charge. The bolt means that it charges. */
export function drawBattery(cr, area, battery) {
    if (!battery)
        return;
    const [width, height] = area.get_surface_size();
    const color = ink(area), body = width - 5;
    const level = Math.max(0, Math.min(1, battery.percent / 100));
    rounded(cr, 1, 1, body - 2, height - 2, 6);
    cr.setSourceRGBA(...color, 0.12);
    cr.fillPreserve();
    cr.setSourceRGBA(...color, 0.55);
    cr.setLineWidth(1.5);
    cr.stroke();
    rounded(cr, body + 1, height * 0.3, 3, height * 0.4, 1.5);
    cr.setSourceRGBA(...color, 0.55);
    cr.fill();
    const fill = level <= 0.12 ? [0.88, 0.11, 0.14] : level <= 0.3 ? [0.96, 0.62, 0.12]
        : [0.18, 0.76, 0.49];
    rounded(cr, 4, 4, Math.max(5, (body - 8) * level), height - 8, 3.5);
    cr.setSourceRGBA(...fill, 1);
    cr.fill();
    if (battery.charging) {
        const [x, y, size] = [body / 2, height / 2, height * 0.36];
        cr.moveTo(x + size * 0.25, y - size);
        for (const [px, py] of [[-0.65, 0.15], [-0.05, 0.15], [-0.25, 1], [0.65, -0.15],
            [0.05, -0.15]])
            cr.lineTo(x + size * px, y + size * py);
        cr.closePath();
        cr.setSourceRGBA(1, 1, 1, 1);
        cr.fillPreserve();
        cr.setSourceRGBA(0, 0, 0, 0.45);
        cr.setLineWidth(1);
        cr.stroke();
    }
}

const glow = load => heat(0.10 + 0.9 * Math.pow((load ?? 0) / 100, 0.7));

export function drawBar(cr, area, part, thermal) {
    const [width, height] = area.get_surface_size();
    const color = ink(area);
    rounded(cr, 0, 0, width, height, height);
    cr.setSourceRGBA(...color, 0.22);
    cr.fill();
    rounded(cr, 0, 0, Math.max(height, width * part), height, height);
    if (thermal)
        cr.setSource(heatGradient(0, 0, width, 0));
    else
        cr.setSourceRGBA(...color, 1);
    cr.fill();
}

export const barCount = (sample, facts) => Math.min(6, coresOf(sample, facts).length);

/** One small bar per core for the top bar; many cores share a bar. */
export function drawCoreBars(cr, area, sample, facts) {
    if (!sample)
        return;
    const loads = coresOf(sample, facts).map(core => core.load);
    const [width, height] = area.get_surface_size();
    const count = barCount(sample, facts);
    const step = width / count;
    const color = ink(area);
    for (let i = 0; i < count; i++) {
        const group = loads.slice(
            Math.floor(i * loads.length / count), Math.floor((i + 1) * loads.length / count));
        const load = Math.max(...group);
        const bar = Math.max(3, height * load / 100);
        rounded(cr, i * step, 0, step - 2, height, 1.5);
        cr.setSourceRGBA(...color, 0.22);
        cr.fill();
        rounded(cr, i * step, height - bar, step - 2, bar, 1.5);
        cr.setSourceRGBA(...heat(0.55 + 0.45 * load / 100), 1);
        cr.fill();
    }
}

export function drawChip(cr, area, sample, facts) {
    if (!sample)
        return;
    const [width] = area.get_surface_size();
    const edge = width * 0.05, size = width - 2 * edge;
    const pads = 9, pad = size * 0.045;
    cr.setSourceRGBA(0.73, 0.60, 0.36, 1);
    for (let i = 0; i < pads; i++) {
        const at = edge + size * (0.12 + 0.76 * i / (pads - 1)) - pad / 2;
        for (const [x, y, w, h] of [
            [at, 0, pad, edge * 1.4], [at, width - edge * 1.4, pad, edge * 1.4],
            [0, at, edge * 1.4, pad], [width - edge * 1.4, at, edge * 1.4, pad]]) {
            rounded(cr, x, y, w, h, 1);
            cr.fill();
        }
    }
    rounded(cr, edge, edge, size, size, size * 0.08);
    const body = new Cairo.LinearGradient(edge, edge, edge + size, edge + size);
    body.addColorStopRGBA(0, 0.17, 0.18, 0.24, 1);
    body.addColorStopRGBA(1, 0.08, 0.08, 0.12, 1);
    cr.setSource(body);
    cr.fillPreserve();
    cr.setSourceRGBA(1, 1, 1, 0.18);
    cr.setLineWidth(1);
    cr.stroke();

    const cores = coresOf(sample, facts);
    const inset = edge + size * 0.10, die = size * 0.80;
    const places = layoutOf(cores, facts.kinds, die);
    cr.save();
    rounded(cr, inset, inset, die, die, 5);
    cr.clip();
    cr.setSourceRGBA(...heat(0), 1);
    cr.paint();
    cores.forEach(({load}, index) => {
        const [left, top, w, h] = places[index];
        const [x, y] = [inset + left, inset + top];
        const [cx, cy, r] = [x + w / 2, y + h / 2, Math.max(w, h) * 0.85];
        const color = glow(load);
        cr.setSourceRGBA(...color, 0.75);
        cr.rectangle(x, y, w, h);
        cr.fill();
        const light = new Cairo.RadialGradient(cx, cy, 0, cx, cy, r);
        light.addColorStopRGBA(0, ...glow(Math.min(100, load * 1.25 + 4)), 0.9);
        light.addColorStopRGBA(1, ...color, 0);
        cr.setSource(light);
        cr.rectangle(x, y, w, h);
        cr.fill();
    });
    cr.setLineWidth(1);
    cores.forEach(({first, load, threads}, index) => {
        const [left, top, w, h] = places[index];
        const [x, y] = [inset + left, inset + top];
        rounded(cr, x + 1.5, y + 1.5, w - 3, h - 3, 3);
        cr.setSourceRGBA(1, 1, 1, facts.kinds[first] === 'efficiency' ? 0.12 : 0.28);
        cr.stroke();
        const color = load > 72 ? [0.11, 0.06, 0.12] : [1, 1, 1];
        let room = h;
        if (threads.length > 1 && w >= 22 && h >= 22) { // How busy each thread is.
            const wide = (w - 10 - 3 * (threads.length - 1)) / threads.length;
            threads.forEach((share, number) => {
                const at = x + 5 + number * (wide + 3), low = y + h - 8;
                rounded(cr, at, low, wide, 3, 1.5);
                cr.setSourceRGBA(...color, 0.25);
                cr.fill();
                if (share > 1) {
                    rounded(cr, at, low, Math.max(3, wide * share / 100), 3, 1.5);
                    cr.setSourceRGBA(...color, 1);
                    cr.fill();
                }
            });
            room -= 7;
        }
        if (w < 34 || room < 22)
            return;
        const text = `${Math.round(load)} %`;
        cr.setFontSize(Math.min(15, w / 3.4));
        const box = cr.textExtents(text);
        cr.moveTo(x + (w - box.width) / 2 - box.xBearing,
            y + (room - box.height) / 2 - box.yBearing);
        cr.setSourceRGBA(...color, 1);
        cr.showText(text);
    });
    cr.restore();
}

/** One line of text. align 0, 0.5, 1 puts x at its left, middle, right. */
function write(cr, area, text, x, y, align = 0, alpha = 0.7, size = 0.76) {
    const layout = area.create_pango_layout(text);
    const font = area.get_theme_node().get_font().copy();
    const height = font.get_size() * size;
    if (font.get_size_is_absolute())
        font.set_absolute_size(height);
    else
        font.set_size(height);
    layout.set_font_description(font);
    const [width] = layout.get_pixel_size();
    cr.setSourceRGBA(...area.acfmInk, alpha);
    cr.moveTo(Math.round(x - width * align), Math.round(y));
    PangoCairo.show_layout(cr, layout);
}

/** A round scale around the values with two to four steps. */
function scale(low, high) {
    const least = 16;
    if (high - low < least) {
        low = Math.max(0, low - (least - high + low) / 2);
        high = low + least;
    }
    for (const step of [5, 10, 20, 50]) {
        const start = Math.floor(low / step) * step, end = Math.ceil(high / step) * step;
        if ((end - start) / step <= 4 || step === 50)
            return [start, end, step];
    }
    return [0, 100, 50];
}

function ago(seconds) {
    if (seconds === 0)
        return _('now');
    return seconds % 60 === 0
        ? _('{count} min ago').replace('{count}', seconds / 60)
        : _('{count} s ago').replace('{count}', seconds);
}

/** Temperature and load of the last minutes, each with its own scale. */
export function drawTrace(cr, area, history, facts) {
    if (history.length < 2)
        return;
    const [width, height] = area.get_surface_size();
    const color = ink(area);
    // The numbers have the colour of the text around, the lines the accent.
    const words = area.get_parent().get_theme_node().get_foreground_color();
    area.acfmInk = [words.red / 255, words.green / 255, words.blue / 255];
    const end = history.at(-1).time;
    const recent = history.filter(row => end - row.time <= 180);
    const age = end - recent[0].time;
    const span = [60, 120, 180].find(s => age <= s) ?? 180;
    const left = 50, right = width - 5, footer = 18, lane = (height - footer) / 2;
    const xOf = time => right - (end - time) * (right - left) / span;

    const grid = (x0, y0, x1, y1, alpha) => {
        cr.setSourceRGBA(...area.acfmInk, alpha);
        cr.setLineWidth(1);
        cr.moveTo(Math.round(x0) + 0.5, Math.round(y0) + 0.5);
        cr.lineTo(Math.round(x1) + 0.5, Math.round(y1) + 0.5);
        cr.stroke();
    };
    const trace = points => {
        cr.moveTo(...points[0]);
        for (let i = 1; i < points.length; i++) {
            const [[x0, y0], [x1, y1]] = [points[i - 1], points[i]];
            cr.curveTo((x0 + x1) / 2, y0, (x0 + x1) / 2, y1, x1, y1);
        }
    };

    const lanes = [['temperature', _('Temperature'), '°C'], ['load', _('Load'), '%']];
    lanes.forEach(([key, title, unit], number) => {
        const rows = recent.filter(row => row[key] !== null);
        if (rows.length < 2)
            return;
        const values = rows.map(row => row[key]);
        const [least, most] = [Math.min(...values), Math.max(...values)];
        const top = number * lane + 21, bottom = (number + 1) * lane - 7;
        const [low, high, step] = key === 'load' ? [0, 100, 50] : scale(least, most);
        const yOf = value => bottom - (bottom - top) * (value - low) / (high - low);

        write(cr, area, title, left, top - 20, 0, 0.9);
        write(cr, area, _('from {low} to {high}').replace('{low}', Math.round(least))
            .replace('{high}', `${Math.round(most)} ${unit}`), right, top - 20, 1);
        const count = (high - low) / step;
        for (let i = 0; i <= count; i++) {
            const y = yOf(low + i * step);
            grid(left, y, right, y, i === 0 ? 0.35 : 0.13);
            if (i === 0 || i === count)
                write(cr, area, `${low + i * step}${unit === '%' ? ' %' : '°'}`,
                    left - 7, y - 8, 1);
        }
        for (let seconds = 0; seconds <= span; seconds += span === 60 ? 15 : 30)
            grid(xOf(end - seconds), top, xOf(end - seconds), bottom, 0.10);

        const points = rows.map(row => [xOf(row.time), yOf(row[key])]);
        const hot = facts.temp_critical ?? 100;
        const [cool, warm] = [low, high].map(v => 0.25 + 0.75 * warmth(v, hot));
        const paint = alpha => {
            if (key === 'load') {
                cr.setSourceRGBA(...color, alpha);
                return;
            }
            const colours = new Cairo.LinearGradient(0, bottom, 0, top);
            for (let i = 0; i <= 8; i++)
                colours.addColorStopRGBA(i / 8, ...heat(cool + (warm - cool) * i / 8), alpha);
            cr.setSource(colours);
        };
        trace(points);
        cr.lineTo(points.at(-1)[0], bottom);
        cr.lineTo(points[0][0], bottom);
        cr.closePath();
        paint(0.25);
        cr.fill();
        trace(points);
        paint(1);
        cr.setLineWidth(2);
        cr.stroke();
        cr.arc(...points.at(-1), 3.5, 0, 2 * Math.PI);
        paint(1);
        cr.fill();
    });
    for (const [seconds, align] of [[span, 0], [span / 2, 0.5], [0, 1]])
        write(cr, area, ago(seconds), xOf(end - seconds), height - footer + 1, align);
}

/** Drawn over the icon of the program, in its own coordinates of 256 units. */
export function drawIcon(cr, area, time, first, load) {
    const [width] = area.get_surface_size();
    cr.scale(width / 256, width / 256);
    const [x, y, radius] = [128, 114, 72], start = 0.75 * Math.PI, turn = 1.5 * Math.PI;
    // The first round sweeps up and settles at the load; then it only breathes.
    const real = Math.max(0.03, load / 100);
    const ease = part => part * part * (3 - 2 * part);
    const level = !first ? real
        : time < 0.5 ? ease(time / 0.5) : 1 - (1 - real) * ease((time - 0.5) / 0.5);
    const pulse = 0.5 - 0.5 * Math.cos(2 * Math.PI * time);

    const glowing = new Cairo.RadialGradient(x, y, 0, x, y, 62);
    glowing.addColorStopRGBA(0, ...heat(0.55 + 0.4 * level), 0.30 + 0.45 * pulse);
    glowing.addColorStopRGBA(1, ...heat(0.55), 0);
    cr.setSource(glowing);
    cr.arc(x, y, 62, 0, 2 * Math.PI);
    cr.fill();

    cr.setLineCap(Cairo.LineCap.BUTT);
    cr.setLineWidth(14);
    cr.setSourceRGBA(0.10, 0.25, 0.40, 1);
    cr.arc(x, y, radius, start, start + turn);
    cr.stroke();
    const parts = 40;
    for (let i = 0; i < parts * level; i++) {
        // Green, yellow, red, as on the gauge of the icon itself.
        const at = i / parts;
        const color = at < 0.5 ? [0.20 + 1.4 * at, 0.83, 0.60 - 0.8 * at]
            : [0.98, 0.83 - 1.1 * (at - 0.5), 0.20];
        const end = Math.min(level, (i + 1.2) / parts);
        cr.setSourceRGBA(...color, 1);
        cr.arc(x, y, radius, start + turn * at, start + turn * end);
        cr.stroke();
    }
    const tip = start + turn * level;
    cr.setSourceRGBA(1, 1, 1, 0.95);
    cr.arc(x + radius * Math.cos(tip), y + radius * Math.sin(tip), 9, 0, 2 * Math.PI);
    cr.fill();

    // The bolt again, brighter with each beat.
    cr.moveTo(133, 88);
    for (const [px, py] of [[113, 117], [126, 117], [122, 140], [143, 109], [130, 109]])
        cr.lineTo(px, py);
    cr.closePath();
    cr.setSourceRGBA(1, 0.85 + 0.12 * pulse, 0.2 + 0.6 * pulse, 1);
    cr.fill();
}
