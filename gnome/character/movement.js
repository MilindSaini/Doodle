// Positions are stage coordinates. Persist fractions of the usable travel range.
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

export function geometry(area, size, scale) {
    const width = 2 * Math.floor(Math.min(size * scale, area.width, area.height / 1.5) / 2);
    const height = width * 1.5;
    return {width, height, left: area.x, top: area.y,
        right: area.x + area.width - width, bottom: area.y + area.height - height};
}

export function bound(box, x, y) {
    return {x: Math.round(clamp(x, box.left, box.right)),
        y: Math.round(clamp(y, box.top, box.bottom))};
}

export function restore(box, rx, ry, padding) {
    if (![rx, ry].every(v => v >= 0 && v <= 1))
        return bound(box, box.right - padding, box.bottom - padding);
    return bound(box, box.left + rx * (box.right - box.left),
        box.top + ry * (box.bottom - box.top));
}

export function fractions(box, point) {
    return [(point.x - box.left) / Math.max(1, box.right - box.left),
        (point.y - box.top) / Math.max(1, box.bottom - box.top)];
}

export function monitorAt(monitors, x, y, fallback) {
    const match = monitors.findIndex(m => x >= m.x && x < m.x + m.width &&
        y >= m.y && y < m.y + m.height);
    return match < 0 ? fallback : match;
}

export function excursion(box, home, distance) {
    const direction = box.right - home.x > home.x - box.left ? 1 : -1;
    return bound(box, home.x + direction * distance, home.y);
}

// Smooth acceleration and a zero-velocity turn at the far end.
export function walk(path, phase) {
    const {from, to, roundTrip} = path;
    const t = (1 - Math.cos(phase * Math.PI * (roundTrip ? 2 : 1))) / 2;
    const returning = roundTrip && phase >= 0.5;
    return {x: Math.round(from.x + t * (to.x - from.x)),
        y: Math.round(from.y + t * (to.y - from.y)),
        left: returning ? to.x > from.x : to.x < from.x};
}
