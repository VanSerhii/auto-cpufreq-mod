// The language of the widget. GNOME Shell translates extensions only into its
// own language, so a different choice is read from the program's own files.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

const DOMAIN = 'auto-cpufreq-mod';
let table = null;

export function setLanguage(language) {
    table = null;
    if (!language || language === 'system')
        return;
    table = new Map(); // English needs no file: the texts in the code are English.
    if (!/^[a-z]{2}(_[A-Z]{2})?$/.test(language) || language === 'en')
        return;
    const file = Gio.File.new_for_path(
        `/usr/share/locale/${language}/LC_MESSAGES/${DOMAIN}.mo`);
    try {
        table = parse(file.load_contents(null)[1]); // A few kilobytes, once.
    } catch (error) {
        console.warn(`auto-cpufreq mod: ${error.message}`);
    }
}

/** The .mo format: two lists of (length, offset), originals and translations. */
function parse(bytes) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const little = view.getUint32(0, true) === 0x950412de;
    const number = at => view.getUint32(at, little);
    const decoder = new TextDecoder();
    const text = at => decoder.decode(
        bytes.subarray(number(at + 4), number(at + 4) + number(at)));
    const [count, originals, translations] = [number(8), number(12), number(16)];
    const words = new Map();
    for (let i = 0; i < count; i++)
        words.set(text(originals + 8 * i), text(translations + 8 * i));
    return words;
}

export function translate(text) {
    return table ? table.get(text) ?? text : GLib.dgettext(DOMAIN, text);
}
