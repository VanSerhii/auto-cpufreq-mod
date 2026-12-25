// Which threads make a core and where it is drawn: the same as in the window
// (core_layout in acfm/ui/scenes.py), so that both show one processor.
const WEIGHTS = {'efficiency': 0.55, 'low-power': 0.45};

/** [{first, threads: [%], load: %, khz}]. The load of a core is the mean of its
 *  threads, so that all cores together give the load of the processor. */
export function coresOf(sample, facts) {
    const loads = sample.core_load;
    const known = (facts.chip?.core_cpus ?? [])
        .map(cpus => cpus.map(String).filter(cpu => cpu in loads))
        .filter(cpus => cpus.length);
    const seen = new Set(known.flat());
    const alone = Object.keys(loads).filter(cpu => !seen.has(cpu)).map(cpu => [cpu]);
    return [...known, ...alone].map(cpus => {
        const threads = cpus.map(cpu => loads[cpu] ?? 0);
        return {
            first: cpus[0], threads,
            load: threads.reduce((sum, load) => sum + load, 0) / threads.length,
            khz: Math.max(...cpus.map(cpu => sample.core_khz?.[cpu] ?? 0)),
        };
    });
}

/** [[x, y, width, height]] for each of the cores in a square of this size. */
export function layoutOf(cores, kinds, size) {
    const groups = new Map();
    cores.forEach((core, index) => {
        const kind = kinds[core.first] ?? '';
        groups.set(kind, [...groups.get(kind) ?? [], index]);
    });
    const space = kind => groups.get(kind).length * (WEIGHTS[kind] ?? 1);
    const whole = [...groups.keys()].reduce((sum, kind) => sum + space(kind), 0);
    const result = [];
    let top = 0;
    for (const [kind, members] of groups) {
        const part = size * space(kind) / whole, count = members.length;
        let columns = Math.max(1, Math.min(count, even(Math.sqrt(
            count * size / Math.max(1, part)))));
        while (columns < count && count % columns)
            columns++;
        const rows = Math.ceil(count / columns);
        members.forEach((core, index) => {
            result[core] = [
                size * (index % columns) / columns,
                top + part * Math.floor(index / columns) / rows,
                size / columns, part / rows];
        });
        top += part;
    }
    return result;
}

/** Halves go to the even neighbour, as Python rounds. */
function even(value) {
    const low = Math.floor(value);
    return value - low === 0.5 ? low + low % 2 : Math.round(value);
}

/** All batteries as one: {percent, watts, charging, seconds until full or empty}. */
export function batteryOf(batteries) {
    if (!batteries?.length)
        return null;
    const sum = key => batteries.reduce((total, one) => total + (one[key] ?? 0), 0);
    const [energy, full, watts] = [sum('energy'), sum('energy_full'), sum('calm')];
    const states = batteries.map(one => one.status);
    const charging = states.includes('Charging'), draining = states.includes('Discharging');
    const waits = batteries.map(one => one.to_full ?? 0);
    return {
        percent: full ? 100 * energy / full : sum('percent') / batteries.length,
        watts: charging || draining ? watts : 0, charging,
        seconds: charging ? Math.max(...waits) || null
            : draining && watts > 0.3 ? 3600 * energy / watts : null,
    };
}

/** 0 to 1: where a frequency is between the lowest and the highest. */
export function speedShare(khz, facts) {
    const [low, high] = [facts.min_khz ?? 0, facts.max_khz ?? 1];
    return Math.max(0, Math.min(1, (khz - low) / Math.max(1, high - low)));
}
