"""Drawing helpers for the infographics: colours, text, paths, animation."""
import math
import time

from gi.repository import Adw, Gdk, Graphene, Gsk, Gtk, Pango

# The colours of a thermal camera. They always mean heat or load, never decoration.
HEAT = ((0.0, "#221c5c"), (0.22, "#5c2391"), (0.45, "#b92d74"), (0.68, "#ee6a35"),
        (0.86, "#fbab3c"), (1.0, "#ffe07a"))
EASE_MS = 360
FRAME_SECONDS = 0.042  # About 24 pictures a second are enough for soft motion.


def rgba(text, alpha=None):
    color = Gdk.RGBA()
    color.parse(text)
    if alpha is not None:
        color.alpha = alpha
    return color


def fade(color, alpha):
    result = color.copy()
    result.alpha = color.alpha * alpha
    return result


def mix(a, b, part):
    result = Gdk.RGBA()
    for name in ("red", "green", "blue", "alpha"):
        setattr(result, name, getattr(a, name) * (1 - part) + getattr(b, name) * part)
    return result


_HEAT = [(at, rgba(text)) for at, text in HEAT]


WHITE_TEXT = rgba("#ffffff")


def heat(value, alpha=1.0):
    """Colour for 0 (cold) to 1 (hot)."""
    value = max(0.0, min(1.0, value))
    for (low, first), (high, second) in zip(_HEAT, _HEAT[1:]):
        if value <= high:
            return fade(mix(first, second, (value - low) / (high - low)), alpha)
    return fade(_HEAT[-1][1], alpha)


def heat_stops(alpha=1.0, low=0.0, high=1.0):
    return [(i / 8, heat(low + (high - low) * i / 8, alpha)) for i in range(9)]


def mode_color(paint, name):
    return {"power-saver": mix(paint.accent, paint.ink, 0.55), "balanced": paint.accent,
            "performance": heat(0.70)}.get(name, fade(paint.ink, 0.3))


def box(x, y, width, height):
    return Graphene.Rect().init(x, y, max(0, width), max(0, height))


def point(x, y):
    return Graphene.Point().init(x, y)


def rounded(x, y, width, height, radius):
    outline = Gsk.RoundedRect()
    outline.init_from_rect(box(x, y, width, height), min(radius, width / 2, height / 2))
    builder = Gsk.PathBuilder.new()
    builder.add_rounded_rect(outline)
    return builder.to_path()


def arc(cx, cy, radius, start, end):
    """Clockwise arc; angles in turns, 0 is at the top."""
    builder = Gsk.PathBuilder.new()
    end = max(end, start + 1e-4)
    steps = max(2, math.ceil((end - start) * 8))
    place = lambda t: (cx + radius * math.sin(t * math.tau), cy - radius * math.cos(t * math.tau))
    builder.move_to(*place(start))
    for index in range(1, steps + 1):
        builder.svg_arc_to(radius, radius, 0, False, True,
                           *place(start + (end - start) * index / steps))
    return builder.to_path()


def smooth(points, floor=None):
    """A soft line through the points that never overshoots them.
    With a floor, the closed area between the line and that height."""
    builder = Gsk.PathBuilder.new()
    if floor is None:
        builder.move_to(*points[0])
    else:
        builder.move_to(points[0][0], floor)
        builder.line_to(*points[0])
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        middle = (x0 + x1) / 2
        builder.cubic_to(middle, y0, middle, y1, x1, y1)
    if floor is not None:
        builder.line_to(points[-1][0], floor)
        builder.close()
    return builder.to_path()


def pen(width, dash=None):
    stroke = Gsk.Stroke.new(width)
    stroke.set_line_cap(Gsk.LineCap.ROUND)
    stroke.set_line_join(Gsk.LineJoin.ROUND)
    if dash:
        stroke.set_dash(dash)
    return stroke


class Painter:
    """A thin layer over Gtk.Snapshot that speaks in points and colours."""

    def __init__(self, widget, snapshot):
        self.widget, self.to = widget, snapshot
        self.text_scale = Adw.LengthUnit.to_px(
            Adw.LengthUnit.SP, 1, widget.get_settings())
        self.ink = widget.get_color()
        self.dim = fade(self.ink, 0.62)
        self.faint = fade(self.ink, 0.14)
        found, accent = widget.get_style_context().lookup_color("accent_color")
        self.accent = accent if found else rgba("#3584e4")
        self.dark = self.ink.red > 0.5

    def fill(self, path, color):
        self.to.append_fill(path, Gsk.FillRule.WINDING, color)

    def stroke(self, path, width, color, dash=None):
        self.to.append_stroke(path, pen(width, dash), color)

    def line(self, x0, y0, x1, y1, color, width=1, dash=None):
        builder = Gsk.PathBuilder.new()
        builder.move_to(x0, y0)
        builder.line_to(x1, y1)
        self.stroke(builder.to_path(), width, color, dash)

    def dot(self, x, y, radius, color):
        self.fill(rounded(x - radius, y - radius, 2 * radius, 2 * radius, radius), color)

    @staticmethod
    def _stops(stops):
        result = []
        for offset, color in stops:
            stop = Gsk.ColorStop()
            stop.offset, stop.color = offset, color
            result.append(stop)
        return result

    def gradient(self, area, start, end, stops):
        self.to.append_linear_gradient(area, point(*start), point(*end), self._stops(stops))

    def fill_gradient(self, path, area, start, end, stops):
        self.to.push_fill(path, Gsk.FillRule.WINDING)
        self.gradient(area, start, end, stops)
        self.to.pop()

    def stroke_gradient(self, path, width, area, start, end, stops):
        self.to.push_stroke(path, pen(width))
        self.gradient(area, start, end, stops)
        self.to.pop()

    def glow(self, x, y, rx, ry, color):
        self.to.append_radial_gradient(
            box(x - rx, y - ry, 2 * rx, 2 * ry), point(x, y), rx, ry, 0, 1,
            self._stops([(0, color), (0.45, fade(color, 0.42)), (1, fade(color, 0))]))

    def text(self, text, x, y, size=11, color=None, weight=400, align=0.0, width=None):
        """Draw one line. align 0, 0.5, 1 puts x at its left, middle, right.
        Returns (width, height)."""
        layout = self.widget.create_pango_layout(text)
        font = self.widget.get_pango_context().get_font_description().copy()
        font.set_absolute_size(size * self.text_scale * 1.333 * Pango.SCALE)
        font.set_weight(weight)
        layout.set_font_description(font)
        features = Pango.AttrList()
        features.insert(Pango.attr_font_features_new("tnum=1"))
        layout.set_attributes(features)
        if width:
            layout.set_width(int(max(1, width) * Pango.SCALE))
            layout.set_ellipsize(Pango.EllipsizeMode.END)
        real_width, height = layout.get_pixel_size()
        self.to.save()
        self.to.translate(point(round(x - real_width * align), round(y)))
        self.to.append_layout(layout, color or self.ink)
        self.to.restore()
        return real_width, height

    def icon(self, name, x, y, size, color):
        theme = Gtk.IconTheme.get_for_display(self.widget.get_display())
        paintable = theme.lookup_icon(
            name, None, int(size), self.widget.get_scale_factor(),
            Gtk.TextDirection.NONE, Gtk.IconLookupFlags.FORCE_SYMBOLIC)
        self.to.save()
        self.to.translate(point(x - size / 2, y - size / 2))
        paintable.snapshot_symbolic(self.to, size, size, [color] * 4)
        self.to.restore()


def blend(old, new, part):
    if isinstance(new, dict):
        old = old if isinstance(old, dict) else {}
        return {k: blend(old.get(k), v, part) for k, v in new.items()}
    if isinstance(new, (int, float)) and not isinstance(new, bool) and (
            isinstance(old, (int, float))):
        return old + (new - old) * part
    return new  # Text, None and first values change at once.


class Canvas(Gtk.Widget):
    """Widget that draws itself in draw() and moves softly to new values.

    It redraws only for a moment after each reading. A power tool must not
    keep the graphics card busy with endless effects.
    """

    def __init__(self, height=100, min_width=200, **options):
        super().__init__(hexpand=True, **options)
        self._sizes = (min_width, height)
        self.values, self._from, self._goal = {}, {}, {}
        self._drawn = 0.0
        self._motion = Adw.TimedAnimation.new(
            self, 0, 1, EASE_MS, Adw.CallbackAnimationTarget.new(self._step))
        self._motion.set_easing(Adw.Easing.EASE_OUT_CUBIC)
        self.set_accessible_role(Gtk.AccessibleRole.IMG)

    def describe(self, text):
        """What a screen reader says instead of the picture."""
        self.update_property([Gtk.AccessibleProperty.LABEL], [text])

    def show(self, **values):
        self._from, self._goal = self.values, {**self._goal, **values}
        self._drawn = 0.0
        self._motion.reset()
        self._motion.play()

    def _step(self, part):
        now = time.monotonic()
        if part < 1 and now - self._drawn < FRAME_SECONDS:
            return
        self._drawn = now
        self.values = blend(self._from, self._goal, part)
        self.queue_draw()

    def height_for(self, width):
        return self._sizes[1]

    def do_get_request_mode(self):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, orientation, for_size):
        if orientation == Gtk.Orientation.HORIZONTAL:
            return self._sizes[0], max(self._sizes[0], 400), -1, -1
        height = self.height_for(for_size if for_size > 0 else 800)
        return height, height, -1, -1

    def do_snapshot(self, snapshot):
        width, height = self.get_width(), self.get_height()
        if width > 8 and height > 8:
            self.draw(Painter(self, snapshot), width, height)

    def draw(self, paint, width, height):
        raise NotImplementedError


class Living(Canvas):
    """A picture in which some things flow evenly, at the full rate of the screen.

    draw() runs only when a value changes. Its result is kept in layers, and between
    them stand the few functions given to moving(), which run for every frame. So a
    big picture costs little. It rests when it is not seen or the window is not used.
    """

    def __init__(self, **options):
        super().__init__(**options)
        self.speeds, self._ways = {}, {}  # Rounds a second, and rounds so far.
        self._layers, self._size = None, None
        self._tick, self._last = 0, 0
        self.connect("map", lambda _w: self.live(self.speeds))
        self.connect("unmap", lambda _w: self._rest())

    def live(self, speeds):
        """{name: speed}. A new speed never makes anything jump."""
        self.speeds = speeds
        wanted = (any(speeds.values()) and self.get_mapped()
                  and self.get_settings().props.gtk_enable_animations)
        if wanted and not self._tick:
            self._last = 0
            self._tick = self.add_tick_callback(self._flow)
        elif not wanted:
            self._rest()

    def way(self, name):
        return self._ways.get(name, 0.0)

    def _rest(self):
        if self._tick:
            self.remove_tick_callback(self._tick)
            self._tick = 0

    def in_view(self):
        window = self.get_root()
        if isinstance(window, Gtk.Window) and not window.is_active():
            return False
        view = self.get_ancestor(Gtk.ScrolledWindow)
        if not view:
            return True
        found, area = self.compute_bounds(view)
        return found and area.get_y() < view.get_height() and (
            area.get_y() + area.get_height() > 0)

    def _flow(self, _widget, frames):
        now = frames.get_frame_time()
        passed, self._last = min(0.1, (now - self._last) / 1e6) if self._last else 0, now
        if passed and self.in_view():
            for name, speed in self.speeds.items():
                self._ways[name] = self._ways.get(name, 0.0) + speed * passed
            Gtk.Widget.queue_draw(self)  # The layers stay as they are.
        return True

    def queue_draw(self):
        self._layers = None
        Gtk.Widget.queue_draw(self)

    def do_css_changed(self, change):
        Canvas.do_css_changed(self, change)
        self._layers = None

    def moving(self, paint, draw):
        """draw(paint) runs for each frame, above all that was drawn before.
        No clip or transformation may be open at this point."""
        self._layers += [paint.to.to_node(), draw]
        paint.to = Gtk.Snapshot()

    def do_snapshot(self, snapshot):
        width, height = self.get_width(), self.get_height()
        if width <= 8 or height <= 8:
            return
        if self._layers is None or self._size != (width, height):
            self._layers, self._size = [], (width, height)
            paint = Painter(self, Gtk.Snapshot())
            self.draw(paint, width, height)
            self._layers.append(paint.to.to_node())
            self._frame = paint
        self._frame.to = snapshot
        for layer in self._layers:
            if callable(layer):
                layer(self._frame)
            elif layer:
                snapshot.append_node(layer)


def picture(draw, widget):
    """Something small that is drawn once and then put in many places."""
    part = Gtk.Snapshot()
    draw(Painter(widget, part))
    return part.to_node()


def put(snapshot, node, x, y, alpha=1.0):
    if alpha <= 0.01:
        return
    snapshot.save()
    snapshot.translate(point(x, y))
    if alpha < 0.99:
        snapshot.push_opacity(alpha)
    snapshot.append_node(node)
    if alpha < 0.99:
        snapshot.pop()
    snapshot.restore()


class Spinning(Canvas):
    """Things that turn evenly, at the full rate of the screen. That stays cheap,
    because the picture and the blades are drawn once and then only turned."""

    def __init__(self, **options):
        super().__init__(**options)
        self.rotors = []   # draw() fills it: (name, x, y, blades drawn around 0, 0)
        self.speeds = {}   # {name: turns per second on the screen}
        self._angles, self._still, self._size = {}, None, None
        self._tick, self._last = 0, 0
        self.connect("map", lambda _w: self.spin(self.speeds))
        self.connect("unmap", lambda _w: self._stop())

    def do_css_changed(self, change):
        Canvas.do_css_changed(self, change)
        self.renew()

    def renew(self):
        """The picture has changed, not only the angle."""
        self._still = None
        self.queue_draw()

    def spin(self, speeds):
        self.speeds = speeds
        turning = any(speeds.values()) and self.get_mapped() and (
            self.get_settings().props.gtk_enable_animations)
        if turning and not self._tick:
            self._last = 0
            self._tick = self.add_tick_callback(self._turn)
        elif not turning:
            self._stop()

    def _stop(self):
        if self._tick:
            self.remove_tick_callback(self._tick)
            self._tick = 0

    def _turn(self, _widget, frames):
        now = frames.get_frame_time()
        passed, self._last = min(0.1, (now - self._last) / 1e6) if self._last else 0, now
        for name, speed in self.speeds.items():
            self._angles[name] = (self._angles.get(name, 0) + 360 * speed * passed) % 360
        self.queue_draw()
        return True

    def do_snapshot(self, snapshot):
        width, height = self.get_width(), self.get_height()
        if width <= 8 or height <= 8:
            return
        if self._still is None or self._size != (width, height):
            part = Gtk.Snapshot()
            self.rotors = []
            self.draw(Painter(self, part), width, height)
            self._still, self._size = part.to_node(), (width, height)
        if self._still:
            snapshot.append_node(self._still)
        for name, x, y, blades in self.rotors:
            snapshot.save()
            snapshot.translate(point(x, y))
            snapshot.rotate(self._angles.get(name, 0))
            snapshot.append_node(blades)
            snapshot.restore()
