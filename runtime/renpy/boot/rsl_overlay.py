# -*- coding: utf-8 -*-
"""In-game Chinese quick overlay (Left Stick click / L3) and optional top-right
performance HUD.

Styled to match the launcher's OLED dark design language (app/ui/ui_internal.h,
app/ui/ui_style.c): pure near-black surfaces (#121215 / #1f1f25), 1 px hairline
borders (#26262d), rounded 9-slice cards/buttons/pills, and the user's chosen
accent colour read from config/loader.json.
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

# Launcher palette (app/ui/ui_internal.h)
_COL_SURFACE = (0x12, 0x12, 0x15)
_COL_SURFACE_HI = (0x1F, 0x1F, 0x25)
_COL_LINE = (0x26, 0x26, 0x2D)
_COL_TEXT = "#f0f0f3"
_COL_DIM = "#9b9ba4"
_COL_RED = (0xFF, 0x4B, 0x2B)
_COL_GREEN = (0x52, 0xD4, 0x8A)
_DEFAULT_ACCENT = (0xFF, 0x5F, 0xA8)  # launcher DEFAULT_ACCENT

_LOADER_CFG_CANDIDATES = (
    "sdmc:/switch/renpy-loader/config/loader.json",
    "/switch/renpy-loader/config/loader.json",
)

_mouse_engaged_last = False
_hud_enabled = False
_frame_cache = {}


def note_mouse_engaged(engaged):
    global _mouse_engaged_last
    _mouse_engaged_last = bool(engaged)


def _cjk_font():
    base = os.path.dirname(os.path.abspath(__file__))
    cand = os.path.join(base, "sdk-fonts", "SourceHanSansLite.ttf")
    if os.path.isfile(cand):
        return cand
    return None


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


def _load_accent_rgb():
    for path in _LOADER_CFG_CANDIDATES:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            rgb = _parse_hex_rgb(data.get("accent"))
            if rgb is not None:
                return rgb
        except Exception:
            continue
    return _DEFAULT_ACCENT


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
    accent_rgb = _load_accent_rgb()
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
        kw = dict(style="default", substitute=False, color=col, size=S(13), bold=bold, outlines=[], yalign=0.5)
        if font:
            kw["font"] = font
        return store.Text(s, **kw)

    sep = _txt("•", _COL_DIM)
    items = [
        _txt(fps_str, accent_hex, bold=True),
        sep,
        _txt(cache_str, _rgb_hex(_COL_GREEN) if perf["cache_limit_mb"] >= 1000 else _COL_TEXT),
        sep,
        _txt(temp_str, _COL_TEXT),
    ]
    if bat_str is not None:
        items.append(sep)
        items.append(_txt(bat_str, _COL_DIM))

    hud_bg = _rounded_frame(S(8), 1, _COL_SURFACE + (210,), _COL_LINE + (235,))
    bar = store.HBox(*items, spacing=S(7))
    win = store.Window(
        bar,
        style="empty",
        background=hud_bg,
        padding=(S(12), S(6)),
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


def _pill(ui, label, value, font, S, tint_rgb, value_color=_COL_TEXT):
    bg = _rounded_frame(
        S(8), 1,
        (tint_rgb[0], tint_rgb[1], tint_rgb[2], 36),
        (tint_rgb[0], tint_rgb[1], tint_rgb[2], 82),
    )
    ui.frame(style="empty", background=bg, padding=(S(10), S(4)), xmargin=0, ymargin=0)
    ui.hbox(spacing=S(5))
    lkw = dict(style="default", substitute=False, color=_COL_DIM, size=S(13), outlines=[], yalign=0.5)
    vkw = dict(style="default", substitute=False, color=value_color, size=S(13), bold=True, outlines=[], yalign=0.5)
    if font:
        lkw["font"] = font
        vkw["font"] = font
    ui.text(label, **lkw)
    ui.text(value, **vkw)
    ui.close()


def _btn(ui, text, action, font, S, accent_rgb, xmin, kind="normal"):
    rad = S(9)
    if kind == "accent":
        idle_fill = _mix(accent_rgb, _COL_SURFACE_HI, 0.22) + (255,)
        idle_bord = _mix(accent_rgb, _COL_LINE, 0.55) + (255,)
        hov_fill = _mix(accent_rgb, _COL_SURFACE, 0.34) + (255,)
        hov_bord = accent_rgb + (255,)
        txt_col = "#ffffff"
    elif kind == "danger":
        idle_fill = _COL_SURFACE_HI + (255,)
        idle_bord = _COL_LINE + (255,)
        hov_fill = _mix(_COL_RED, _COL_SURFACE, 0.24) + (255,)
        hov_bord = _COL_RED + (255,)
        txt_col = "#ff9a88"
    else:
        idle_fill = _COL_SURFACE_HI + (255,)
        idle_bord = _COL_LINE + (255,)
        hov_fill = _mix(accent_rgb, _COL_SURFACE, 0.14) + (255,)
        hov_bord = accent_rgb + (255,)
        txt_col = _COL_TEXT

    idle_bg = _rounded_frame(rad, 1, idle_fill, idle_bord)
    hover_bg = _rounded_frame(rad, max(2, S(2)), hov_fill, hov_bord)

    ui.button(
        style="empty",
        action=action,
        xminimum=xmin,
        xmaximum=xmin,
        padding=(S(10), S(10)),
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
        size=S(16),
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
    accent_rgb = _load_accent_rgb()
    accent_hex = _rgb_hex(accent_rgb)
    hide = store.Hide(SCREEN_NAME)

    try:
        used, total = _rslnx.memory()
        mem_str = "%d/%dM" % (used >> 20, total >> 20)
    except Exception:
        mem_str = "--"
    try:
        soc, _pcb, bat = _rslnx.telemetry()
        hw_str = "%s • %s" % (
            "%.1f°C" % soc if soc > 0 else "--",
            "%d%%" % bat if bat >= 0 else "--",
        )
    except Exception:
        hw_str = "--"

    perf = rsl_compat.get_perf_stats()
    cache_str = "%d/%dM (%d张)" % (
        perf["cache_used_mb"],
        perf["cache_limit_mb"],
        perf["cache_count"],
    )
    hz = rsl_compat.get_target_hz()
    hz_short = "120Hz" if hz >= 120 else "60Hz"
    fps_str = _format_fps(perf, hz, for_hud=False)
    spd_short = _speed_short(_rslnx.cursor_speed())

    card_w = S(840)
    pad_x = S(24)
    pad_y = S(20)
    col_gap = S(12)
    inner_w = card_w - pad_x * 2
    col3_w = (inner_w - col_gap * 2) // 3
    col2_w = (inner_w - col_gap) // 2

    card_bg = _rounded_frame(S(14), 1, _COL_SURFACE + (246,), _COL_LINE + (255,))

    tkw_title = dict(style="default", substitute=False, color=_COL_TEXT, size=S(22), bold=True, outlines=[], yalign=0.5)
    tkw_badge = dict(style="default", substitute=False, color=accent_hex, size=S(12), bold=True, outlines=[], yalign=0.5)
    tkw_mouse = dict(style="default", substitute=False, color=_rgb_hex(_COL_GREEN), size=S(12), bold=True, outlines=[], yalign=0.5)
    tkw_hint = dict(style="default", substitute=False, color=_COL_DIM, size=S(12), outlines=[], xmaximum=inner_w)
    if font:
        tkw_title["font"] = font
        tkw_badge["font"] = font
        tkw_mouse["font"] = font
        tkw_hint["font"] = font

    # Deep OLED scrim
    ui.add(store.Solid("#000000c2"))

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
    ui.vbox(spacing=S(11))

    # Header row: plain hbox (never ui.fixed, which expands yfill=True to full screen height)
    ui.hbox(spacing=S(10))
    ui.text("rpynx 快捷菜单", **tkw_title)
    ui.frame(
        style="empty",
        yalign=0.5,
        padding=(S(10), S(4)),
        xmargin=0,
        ymargin=0,
        background=_rounded_frame(S(8), 1, accent_rgb + (34,), accent_rgb + (96,)),
    )
    ui.text("Switch 2 • v1.1.1", **tkw_badge)
    if _mouse_engaged_last:
        ui.frame(
            style="empty",
            yalign=0.5,
            padding=(S(10), S(4)),
            xmargin=0,
            ymargin=0,
            background=_rounded_frame(S(8), 1, _COL_GREEN + (32,), _COL_GREEN + (96,)),
        )
        ui.text("Joy-Con 2 鼠标已激活", **tkw_mouse)
    ui.close()

    # Single compact telemetry pill row
    ui.hbox(spacing=S(8))
    cache_ok = perf["cache_limit_mb"] >= 1000
    _pill(ui, "缓存", cache_str, font, S, _COL_GREEN if cache_ok else _COL_LINE, _rgb_hex(_COL_GREEN) if cache_ok else _COL_TEXT)
    _pill(ui, "帧率", fps_str, font, S, accent_rgb, accent_hex)
    _pill(ui, "内存", mem_str, font, S, _COL_LINE)
    _pill(ui, "状态", hw_str, font, S, _COL_LINE)
    ui.close()

    # Hairline divider
    ui.add(store.Solid("#26262d", xsize=inner_w, ysize=1))

    # Game actions (2 rows x 3 cols)
    ui.hbox(spacing=col_gap)
    _btn(ui, "快速存档", _run_and_close(_quick_save), font, S, accent_rgb, col3_w, kind="accent")
    _btn(ui, "快速读档", _run_and_close(_quick_load), font, S, accent_rgb, col3_w)
    _btn(ui, "隐藏界面 (纯享 CG)", _run_and_close(_hide_ui), font, S, accent_rgb, col3_w)
    ui.close()

    ui.hbox(spacing=col_gap)
    _btn(ui, "对话历史", _run_and_close(_show_history), font, S, accent_rgb, col3_w)
    _btn(ui, "切换自动阅读", _run_and_close(_toggle_auto), font, S, accent_rgb, col3_w)
    _btn(ui, "游戏系统菜单", _run_and_close(_open_menu), font, S, accent_rgb, col3_w)
    ui.close()

    # Switch 2 hardware & HUD toggles (1 row x 3 cols)
    ui.hbox(spacing=col_gap)
    _btn(ui, "刷新率：%s" % hz_short, _toggle_hz, font, S, accent_rgb, col3_w)
    _btn(ui, "指针速度：%s" % spd_short, _cycle_speed, font, S, accent_rgb, col3_w)
    _btn(
        ui,
        "性能浮窗：%s" % ("开" if _hud_enabled else "关"),
        _toggle_hud,
        font,
        S,
        accent_rgb,
        col3_w,
        kind="accent" if _hud_enabled else "normal",
    )
    ui.close()

    # Resume / clean exit
    quit_cls = getattr(store, "Quit", None)
    quit_action = [hide, quit_cls(confirm=False)] if quit_cls is not None else _run_and_close(_quit_to_loader)
    ui.hbox(spacing=col_gap)
    _btn(ui, "继续游戏 (B / L3)", hide, font, S, accent_rgb, col2_w, kind="accent")
    _btn(ui, "安全退出并返回启动器", quit_action, font, S, accent_rgb, col2_w, kind="danger")
    ui.close()

    # Footer hints
    ui.add(store.Solid("#26262d", xsize=inner_w, ysize=1))
    ui.text(
        "手柄：A 确认 • B 回退 • X 隐藏 • Y 历史 • L/R 回滚 • ZL 自动 • ZR 快进  |  触屏：双指菜单 • 三指隐藏  |  Joy-Con 2 放桌面即变鼠标",
        **tkw_hint
    )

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
