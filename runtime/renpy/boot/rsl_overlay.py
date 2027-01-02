# -*- coding: utf-8 -*-
"""In-game Chinese quick overlay (Left Stick click / L3) and optional top-right
performance HUD.

Styled to match the launcher's Sphaira-inspired deep blue-gray design language
(app/ui/ui_internal.h, app/ui/ui_style.c): deep ocean-slate panels (#193241),
crisp hairline borders (#335E77), bright cool secondary text (#BED0D6),
Switch 2 native weight-400 CJK shared font, and the user's chosen accent
colour read from config/loader.json.
"""
from __future__ import print_function
import json
import math
import os
import struct
import zlib

import renpy
import _rslnx
import rsl_compat

SCREEN_NAME = "_rsl_overlay"
HUD_SCREEN_NAME = "_rsl_perf_hud"
_SPEED_PRESETS = (
    ("慢", 0.55),
    ("中", 0.90),
    ("快", 1.35),
)

# Built-in paired themes (background + accent) mirrored from app/ui/ui_style.c
_THEMES = {
    "ocean": {
        "surface": (0x19, 0x32, 0x41),
        "surface_hi": (0x20, 0x3D, 0x50),
        "focus_bg": (0x21, 0x46, 0x5A),
        "line": (0x33, 0x5E, 0x77),
        "text": "#fbfbfb",
        "dim": "#bed0d6",
        "accent": (0x32, 0xFF, 0xCF),
    },
    "switch2": {
        "surface": (0x28, 0x28, 0x2B),
        "surface_hi": (0x33, 0x33, 0x38),
        "focus_bg": (0x3B, 0x3C, 0x42),
        "line": (0x4C, 0x4D, 0x54),
        "text": "#f2f2f5",
        "dim": "#b8bac2",
        "accent": (0x60, 0xA5, 0xFA),
    },
    "oled": {
        "surface": (0x12, 0x12, 0x15),
        "surface_hi": (0x1F, 0x1F, 0x25),
        "focus_bg": (0x24, 0x24, 0x2C),
        "line": (0x2E, 0x2E, 0x38),
        "text": "#f5f5f7",
        "dim": "#a6a8b3",
        "accent": (0xFF, 0x5F, 0xA8),
    },
    "midnight": {
        "surface": (0x24, 0x24, 0x36),
        "surface_hi": (0x30, 0x30, 0x47),
        "focus_bg": (0x38, 0x38, 0x54),
        "line": (0x4B, 0x4B, 0x6B),
        "text": "#f5f7ff",
        "dim": "#bac2de",
        "accent": (0xA7, 0x8B, 0xFA),
    },
    "forest": {
        "surface": (0x18, 0x2D, 0x28),
        "surface_hi": (0x21, 0x3D, 0x36),
        "focus_bg": (0x25, 0x47, 0x3E),
        "line": (0x35, 0x63, 0x58),
        "text": "#f4fbf8",
        "dim": "#b3cfc6",
        "accent": (0x52, 0xD4, 0x8A),
    },
    "graphite": {
        "surface": (0x28, 0x25, 0x22),
        "surface_hi": (0x35, 0x30, 0x2C),
        "focus_bg": (0x3F, 0x39, 0x34),
        "line": (0x53, 0x4B, 0x44),
        "text": "#f7f4f0",
        "dim": "#c7beb4",
        "accent": (0xFF, 0xB5, 0x47),
    },
}
_COL_RED = (0xFF, 0x4B, 0x2B)
_COL_GREEN = (0x52, 0xD4, 0x8A)

_SYS_CJK_FONT_CANDIDATES = (
    "sdmc:/switch/renpy-loader/cache/sys_zh.ttf",
    "/switch/renpy-loader/cache/sys_zh.ttf",
)
_SYS_STD_FONT_CANDIDATES = (
    "sdmc:/switch/renpy-loader/cache/sys_std.ttf",
    "/switch/renpy-loader/cache/sys_std.ttf",
)

_LOADER_CFG_CANDIDATES = (
    "sdmc:/switch/renpy-loader/config/loader.json",
    "/switch/renpy-loader/config/loader.json",
)

_mouse_engaged_last = False
_hud_enabled = False
_frame_cache = {}
_overlay_font_cache = None


def note_mouse_engaged(engaged):
    global _mouse_engaged_last
    _mouse_engaged_last = bool(engaged)


def _first_existing(paths):
    for p in paths:
        if os.path.isfile(p):
            return p
    return None


def _cjk_font():
    """Return a FontGroup pairing Switch 2's native Regular (400) Simplified
    Chinese font with its Standard Latin/symbol font so every glyph (CJK,
    ASCII, digits, °, %, |) renders crisply without missing-glyph boxes."""
    global _overlay_font_cache
    if _overlay_font_cache is not None:
        return _overlay_font_cache

    sys_zh = _first_existing(_SYS_CJK_FONT_CANDIDATES)
    sys_std = _first_existing(_SYS_STD_FONT_CANDIDATES)
    base = os.path.dirname(os.path.abspath(__file__))
    sdk_zh = os.path.join(base, "sdk-fonts", "SourceHanSansLite.ttf")
    if not os.path.isfile(sdk_zh):
        sdk_zh = None

    fg_cls = getattr(renpy.store, "FontGroup", None)
    if sys_zh and fg_cls is not None:
        latin = sys_std or sdk_zh or sys_zh
        try:
            fg = fg_cls()
            fg.add(sys_zh, 0x3000, 0x9FFF)
            fg.add(sys_zh, 0xFF00, 0xFFEF)
            fg.add(latin, None, None)
            _overlay_font_cache = fg
            return fg
        except Exception:
            pass

    _overlay_font_cache = sys_zh or sdk_zh
    return _overlay_font_cache


def _parse_hex_rgb(val):
    if not isinstance(val, str):
        return None
    s = val.strip()
    if s.lower() == "blue":
        return (0x25, 0xD0, 0xF2)
    if s.startswith("#") and len(s) == 7:
        try:
            n = int(s[1:], 16)
            return ((n >> 16) & 0xFF, (n >> 8) & 0xFF, n & 0xFF)
        except ValueError:
            return None
    return None


def _load_visual_cfg():
    for path in _LOADER_CFG_CANDIDATES:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            key = str(data.get("theme", "ocean") or "ocean").strip().lower()
            theme = _THEMES.get(key, _THEMES["ocean"])
            return theme, theme["accent"]
        except Exception:
            continue
    t = _THEMES["ocean"]
    return t, t["accent"]


def _mix(c1, c2, ratio):
    """Mix c1 into c2 by ratio (0.0 = c2, 1.0 = c1)."""
    inv = 1.0 - ratio
    return (
        int(round(c1[0] * ratio + c2[0] * inv)),
        int(round(c1[1] * ratio + c2[1] * inv)),
        int(round(c1[2] * ratio + c2[2] * inv)),
    )


def _rgb_hex(rgb):
    return "#%02x%02x%02x" % rgb


def _png_chunk(tag, payload):
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def _make_rounded_png(radius, border, fill_rgba, border_rgba):
    """Generate a tiny anti-aliased rounded-rectangle RGBA PNG for 9-slice Frame."""
    pad = radius + border + 1
    size = pad * 2 + 2
    half = size / 2.0
    bx = half - radius
    by = half - radius
    r_out = float(radius)

    fr, fg, fb, fa = fill_rgba
    br, bg, bb, ba = border_rgba

    rows = []
    for y in range(size):
        py = (y + 0.5) - half
        ay = abs(py) - by
        row = bytearray([0])
        for x in range(size):
            px = (x + 0.5) - half
            ax = abs(px) - bx
            qx = ax if ax > 0.0 else 0.0
            qy = ay if ay > 0.0 else 0.0
            d = math.hypot(qx, qy) + min(max(ax, ay), 0.0) - r_out
            cov_out = max(0.0, min(1.0, 0.5 - d))
            if cov_out <= 0.0:
                row.extend((0, 0, 0, 0))
                continue
            if border > 0 and ba > 0:
                d_in = d + border
                cov_in = max(0.0, min(1.0, 0.5 - d_in))
                w_fill = cov_in * (fa / 255.0)
                w_bord = max(0.0, cov_out - cov_in) * (ba / 255.0)
                w_tot = w_fill + w_bord
                if w_tot <= 0.0001:
                    row.extend((0, 0, 0, 0))
                else:
                    r = int(round((fr * w_fill + br * w_bord) / w_tot))
                    g = int(round((fg * w_fill + bg * w_bord) / w_tot))
                    b = int(round((fb * w_fill + bb * w_bord) / w_tot))
                    a = int(round(min(1.0, w_tot) * 255.0))
                    row.extend((r, g, b, a))
            else:
                a = int(round(cov_out * fa))
                row.extend((fr, fg, fb, a))
        rows.append(bytes(row))

    raw = b"".join(rows)
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(raw, 6))
        + _png_chunk(b"IEND", b"")
    )
    return png, pad


def _rounded_frame(radius, border, fill_rgba, border_rgba):
    key = (int(radius), int(border), fill_rgba, border_rgba)
    cached = _frame_cache.get(key)
    if cached is not None:
        return cached
    try:
        png, pad = _make_rounded_png(int(radius), int(border), fill_rgba, border_rgba)
        name = "_rsl_ui_%d_%d_%02x%02x%02x%02x_%02x%02x%02x%02x.png" % (
            int(radius),
            int(border),
            fill_rgba[0], fill_rgba[1], fill_rgba[2], fill_rgba[3],
            border_rgba[0], border_rgba[1], border_rgba[2], border_rgba[3],
        )
        img = renpy.display.im.Data(png, name)
        frame = renpy.store.Frame(img, pad, pad)
    except Exception:
        frame = renpy.store.Solid("#%02x%02x%02x%02x" % fill_rgba)
    _frame_cache[key] = frame
    return frame


def _scale_fn():
    """Match launcher scaling: 1.0 at 720p, 1.5 at 1080p (S(v) in ui_internal.h)."""
    w = getattr(renpy.config, "screen_width", 1280) or 1280
    factor = max(0.85, min(1.6, float(w) / 1280.0))

    def S(v):
        return max(1, int(round(v * factor)))

    return S


def _speed_short(val):
    best_name = "中"
    best_diff = 999.0
    for name, target in _SPEED_PRESETS:
        d = abs(val - target)
        if d < best_diff:
            best_diff = d
            best_name = name
    return best_name


def _cycle_speed():
    cur = _rslnx.cursor_speed()
    idx = 0
    best_diff = 999.0
    for i, (_name, target) in enumerate(_SPEED_PRESETS):
        d = abs(cur - target)
        if d < best_diff:
            best_diff = d
            idx = i
    next_name, next_val = _SPEED_PRESETS[(idx + 1) % len(_SPEED_PRESETS)]
    _rslnx.cursor_speed(next_val)
    renpy.exports.notify("虚拟指针速度：%s" % next_name)
    renpy.exports.restart_interaction()


def _toggle_hz():
    new_hz = 60 if rsl_compat.get_target_hz() >= 120 else 120
    rsl_compat.set_target_hz(new_hz)
    renpy.exports.notify("刷新率已切换：%s" % ("120Hz VRR" if new_hz >= 120 else "60Hz 省电"))
    renpy.exports.restart_interaction()


def _toggle_hud():
    global _hud_enabled
    install()
    _hud_enabled = not _hud_enabled
    always = getattr(renpy.config, "always_shown_screens", None)
    if _hud_enabled:
        if isinstance(always, list) and HUD_SCREEN_NAME not in always:
            always.append(HUD_SCREEN_NAME)
        renpy.exports.show_screen(HUD_SCREEN_NAME)
        renpy.exports.notify("右上角性能浮窗已开启")
    else:
        if isinstance(always, list) and HUD_SCREEN_NAME in always:
            always.remove(HUD_SCREEN_NAME)
        renpy.exports.hide_screen(HUD_SCREEN_NAME)
        renpy.exports.notify("右上角性能浮窗已关闭")
    renpy.exports.restart_interaction()


def _control_exceptions():
    excs = [SystemExit]
    for mod, name in (
        (renpy.game, "QuitException"),
        (renpy.game, "FullRestartException"),
        (renpy.game, "UtterRestartException"),
        (renpy.game, "JumpException"),
        (renpy.game, "JumpOutException"),
        (renpy.game, "CallException"),
        (renpy.game, "EndReplay"),
        (renpy.display.core, "IgnoreEvent"),
        (renpy.display.core, "EndInteraction"),
    ):
        cls = getattr(mod, name, None)
        if isinstance(cls, type):
            excs.append(cls)
    return tuple(excs)


def _run_and_close(fn):
    def _act():
        renpy.exports.hide_screen(SCREEN_NAME)
        try:
            fn()
        except _control_exceptions():
            raise
        except Exception as e:
            renpy.exports.notify("操作失败：%s" % e)
        renpy.exports.restart_interaction()
    return _act


def _quick_save():
    act = getattr(renpy.store, "QuickSave", None)
    if act is not None:
        renpy.exports.run(act())
    else:
        renpy.exports.save("quick-1")
        renpy.exports.notify("已快速存档")


def _quick_load():
    act = getattr(renpy.store, "QuickLoad", None)
    if act is not None:
        renpy.exports.run(act())
    else:
        renpy.exports.notify("此游戏未提供快速读档")


def _hide_ui():
    renpy.exports.queue_event("hide_windows")


def _show_history():
    if renpy.exports.has_screen("history"):
        rsl_compat.trim_history()
        renpy.exports.run(renpy.store.ShowMenu("history"))
    else:
        renpy.exports.notify("此游戏没有对话历史页面")


def _toggle_auto():
    renpy.exports.queue_event("toggle_afm")


def _open_menu():
    renpy.exports.queue_event("game_menu")


def _quit_to_loader():
    renpy.exports.quit()


def _format_fps(perf, hz, for_hud=False):
    tag = "120Hz" if hz >= 120 else "60Hz"
    fps = perf.get("fps")
    if perf.get("idle") or (for_hud and fps is not None and fps <= 2.2):
        return "静帧 (%s)" % tag
    if fps is not None:
        return "%.0f fps" % fps if for_hud else "%.0f fps (%s)" % (fps, tag)
    return tag


def _render_perf_hud(st, at):
    """DynamicDisplayable callback: refreshes top-right HUD every 1.0 s
    without calling restart_interaction() so animations/transitions stay smooth."""
    store = renpy.store
    S = _scale_fn()
    font = _cjk_font()
    theme, accent_rgb = _load_visual_cfg()
    accent_hex = _rgb_hex(accent_rgb)

    perf = rsl_compat.get_perf_stats()
    hz = rsl_compat.get_target_hz()
    fps_str = _format_fps(perf, hz, for_hud=True)
    cache_str = "缓存 %d/%dM" % (perf["cache_used_mb"], perf["cache_limit_mb"])

    try:
        soc, _pcb, bat = _rslnx.telemetry()
        temp_str = "%.1f°C" % soc if soc > 0 else "--"
        bat_str = "%d%%" % bat if bat >= 0 else None
    except Exception:
        temp_str, bat_str = "--", None

    def _txt(s, col, bold=False):
        kw = dict(style="default", substitute=False, color=col, size=S(16), bold=bold, outlines=[], yalign=0.5)
        if font:
            kw["font"] = font
        return store.Text(s, **kw)

    sep = _txt("|", theme["dim"])
    items = [
        _txt(fps_str, accent_hex, bold=True),
        sep,
        _txt(cache_str, _rgb_hex(_COL_GREEN) if perf["cache_limit_mb"] >= 1000 else theme["text"]),
        sep,
        _txt(temp_str, theme["text"]),
    ]
    if bat_str is not None:
        items.append(sep)
        items.append(_txt(bat_str, theme["dim"]))

    hud_bg = _rounded_frame(S(8), 1, theme["surface"] + (242,), theme["line"] + (245,))
    bar = store.HBox(*items, spacing=S(9))
    win = store.Window(
        bar,
        style="empty",
        background=hud_bg,
        padding=(S(14), S(7)),
        xmargin=0,
        ymargin=0,
        xalign=1.0,
        yalign=0.0,
        xoffset=-S(14),
        yoffset=S(12),
    )
    return win, 1.0


def _hud_screen(**kwargs):
    renpy.ui.add(renpy.store.DynamicDisplayable(_render_perf_hud))


def _pill(ui, label, value, font, S, theme, tint_rgb, value_color=None):
    if value_color is None:
        value_color = theme["text"]
    bg = _rounded_frame(
        S(8), 1,
        (tint_rgb[0], tint_rgb[1], tint_rgb[2], 42),
        (tint_rgb[0], tint_rgb[1], tint_rgb[2], 110),
    )
    ui.frame(style="empty", background=bg, padding=(S(9), S(5)), xmargin=0, ymargin=0)
    ui.hbox(spacing=S(5))
    lkw = dict(style="default", substitute=False, color=theme["dim"], size=S(15), outlines=[], yalign=0.5)
    vkw = dict(style="default", substitute=False, color=value_color, size=S(15), bold=True, outlines=[], yalign=0.5)
    if font:
        lkw["font"] = font
        vkw["font"] = font
    ui.text(label, **lkw)
    ui.text(value, **vkw)
    ui.close()


def _btn(ui, text, action, font, S, theme, accent_rgb, xmin, kind="normal"):
    rad = S(10)
    surf_hi = theme["surface_hi"]
    focus_bg = theme["focus_bg"]
    line = theme["line"]
    if kind == "accent":
        idle_fill = _mix(accent_rgb, focus_bg, 0.16) + (255,)
        idle_bord = _mix(accent_rgb, line, 0.70) + (255,)
        hov_fill = _mix(accent_rgb, focus_bg, 0.28) + (255,)
        hov_bord = accent_rgb + (255,)
        txt_col = theme["text"]
    elif kind == "danger":
        idle_fill = surf_hi + (255,)
        idle_bord = line + (255,)
        hov_fill = _mix(_COL_RED, focus_bg, 0.28) + (255,)
        hov_bord = _COL_RED + (255,)
        txt_col = "#ffb0a0"
    else:
        idle_fill = surf_hi + (255,)
        idle_bord = line + (255,)
        hov_fill = focus_bg + (255,)
        hov_bord = accent_rgb + (255,)
        txt_col = theme["text"]

    idle_bg = _rounded_frame(rad, 1, idle_fill, idle_bord)
    hover_bg = _rounded_frame(rad, max(2, S(2)), hov_fill, hov_bord)

    ui.button(
        style="empty",
        action=action,
        xminimum=xmin,
        xmaximum=xmin,
        padding=(S(12), S(12)),
        xmargin=0,
        ymargin=0,
        background=idle_bg,
        hover_background=hover_bg,
        selected_background=hover_bg,
    )
    tkw = dict(
        style="default",
        substitute=False,
        color=txt_col,
        hover_color="#ffffff",
        size=S(17),
        outlines=[],
        xalign=0.5,
        yalign=0.5,
    )
    if font:
        tkw["font"] = font
    ui.text(text, **tkw)


def _overlay_screen(**kwargs):
    ui, store = renpy.ui, renpy.store
    S = _scale_fn()
    font = _cjk_font()
    theme, accent_rgb = _load_visual_cfg()
    accent_hex = _rgb_hex(accent_rgb)
    line_hex = _rgb_hex(theme["line"])
    hide = store.Hide(SCREEN_NAME)

    try:
        soc, _pcb, bat = _rslnx.telemetry()
        temp_str = "%.0f°C" % soc if soc > 0 else None
        bat_str = "%d%%" % bat if bat >= 0 else None
    except Exception:
        temp_str, bat_str = None, None

    hz = rsl_compat.get_target_hz()
    hz_short = "120Hz" if hz >= 120 else "60Hz"
    spd_short = _speed_short(_rslnx.cursor_speed())

    meta_parts = [hz_short]
    if temp_str:
        meta_parts.append(temp_str)
    if bat_str:
        meta_parts.append(bat_str)
    if _mouse_engaged_last:
        meta_parts.append("鼠标已启用")
    meta_str = "  |  ".join(meta_parts)

    card_w = S(760)
    pad_x = S(28)
    pad_y = S(24)
    col_gap = S(14)
    inner_w = card_w - pad_x * 2
    col3_w = (inner_w - col_gap * 2) // 3
    col2_w = (inner_w - col_gap) // 2

    card_bg = _rounded_frame(S(16), 1, theme["surface"] + (248,), theme["line"] + (255,))

    tkw_title = dict(style="default", substitute=False, color=theme["text"], size=S(23), bold=True, outlines=[], yalign=0.5)
    tkw_meta = dict(style="default", substitute=False, color=theme["dim"], size=S(15), outlines=[], yalign=0.5)
    if font:
        tkw_title["font"] = font
        tkw_meta["font"] = font

    # Balanced scrim (#000000B4)
    ui.add(store.Solid("#000000b4"))

    ui.frame(
        style="empty",
        xalign=0.5,
        yalign=0.5,
        xminimum=card_w,
        xmaximum=card_w,
        padding=(pad_x, pad_y),
        xmargin=0,
        ymargin=0,
        background=card_bg,
    )
    ui.vbox(spacing=S(14))

    # Clean single-line header: fixed height so it never expands vertically
    ui.fixed(xsize=inner_w, ysize=S(34))
    ui.text("快捷菜单", xalign=0.0, **tkw_title)
    ui.text(meta_str, xalign=1.0, **tkw_meta)
    ui.close()

    # Hairline divider
    ui.add(store.Solid(line_hex, xsize=inner_w, ysize=1))

    # Game actions (2 rows x 3 cols)
    ui.hbox(spacing=col_gap)
    _btn(ui, "快速存档", _run_and_close(_quick_save), font, S, theme, accent_rgb, col3_w, kind="accent")
    _btn(ui, "快速读档", _run_and_close(_quick_load), font, S, theme, accent_rgb, col3_w)
    _btn(ui, "隐藏界面", _run_and_close(_hide_ui), font, S, theme, accent_rgb, col3_w)
    ui.close()

    ui.hbox(spacing=col_gap)
    _btn(ui, "对话历史", _run_and_close(_show_history), font, S, theme, accent_rgb, col3_w)
    _btn(ui, "自动阅读", _run_and_close(_toggle_auto), font, S, theme, accent_rgb, col3_w)
    _btn(ui, "系统菜单", _run_and_close(_open_menu), font, S, theme, accent_rgb, col3_w)
    ui.close()

    # Hardware toggles (1 row x 3 cols)
    ui.hbox(spacing=col_gap)
    _btn(ui, "刷新率 %s" % hz_short, _toggle_hz, font, S, theme, accent_rgb, col3_w)
    _btn(ui, "指针 %s" % spd_short, _cycle_speed, font, S, theme, accent_rgb, col3_w)
    _btn(
        ui,
        "性能浮窗 %s" % ("开" if _hud_enabled else "关"),
        _toggle_hud,
        font,
        S,
        theme,
        accent_rgb,
        col3_w,
        kind="accent" if _hud_enabled else "normal",
    )
    ui.close()

    # Hairline divider before bottom actions
    ui.add(store.Solid(line_hex, xsize=inner_w, ysize=1))

    # Resume / clean exit
    quit_cls = getattr(store, "Quit", None)
    quit_action = [hide, quit_cls(confirm=False)] if quit_cls is not None else _run_and_close(_quit_to_loader)
    ui.hbox(spacing=col_gap)
    _btn(ui, "继续游戏", hide, font, S, theme, accent_rgb, col2_w, kind="accent")
    _btn(ui, "返回启动器", quit_action, font, S, theme, accent_rgb, col2_w, kind="danger")
    ui.close()

    ui.close()
    ui.key("game_menu", action=hide)
    ui.key("rollback", action=hide)
    ui.key("rsl_overlay", action=hide)


def install():
    if renpy.display.screen.get_screen_variant(SCREEN_NAME) is None:
        renpy.exports.define_screen(SCREEN_NAME, _overlay_screen, modal="True", zorder="1001")
    if renpy.display.screen.get_screen_variant(HUD_SCREEN_NAME) is None:
        renpy.exports.define_screen(HUD_SCREEN_NAME, _hud_screen, modal="False", zorder="999")


def toggle():
    try:
        install()
        if renpy.exports.get_screen(SCREEN_NAME) is not None:
            renpy.exports.hide_screen(SCREEN_NAME)
        else:
            renpy.exports.show_screen(SCREEN_NAME)
        renpy.exports.restart_interaction()
    except Exception as e:
        renpy.exports.notify("快捷菜单打开失败：%r" % e)
