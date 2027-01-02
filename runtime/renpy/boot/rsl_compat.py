# -*- coding: utf-8 -*-
"""Engine fixes some games need on the Switch, for rsl_bridge: Ren'Py 7.x games'
gui values across a language change, links and folder buttons, and audio streams
left running at exit."""
from __future__ import print_function
import io
import os
import sys

import renpy

from rsl_locale import tr

_real_listdir = os.listdir
_real_io_open = io.open
try:
    import builtins as _builtins
except ImportError:
    import __builtin__ as _builtins
_real_builtin_open = _builtins.open
_text_type = str if sys.version_info[0] >= 3 else basestring


def _log(msg):
    print(msg)
    sys.stdout.flush()


def _old_language_change():
    """True for games made with Ren'Py 7.5.3/8.0.3 or older (script_version.txt)."""
    v = renpy.config.script_version
    return bool(v) and (v <= (7, 5, 3) or (v[0] == 8 and v <= (8, 0, 3)))


def install_language():
    """Ren'Py 8.5.3 re-runs every `define gui.*` when the language changes;
    7.5.3/8.0.3 did that only in gui.rebuild(). A 7.x game that sets gui values
    in `init python` lost them (Forbidden Fantasy: button text size back to 0,
    every button label invisible, hardware run 13). For such games, skip that
    redefine unless gui.rebuild() asks for it (rebuild=True)."""
    if getattr(sys.modules.get("renpy"), "version_tuple", (8,))[0] < 8:
        return
    import renpy.ast
    import renpy.exports
    import renpy.translation

    redefine, change_language = renpy.ast.redefine, renpy.translation.change_language
    skip = []

    def compat_redefine(stores):
        if not (skip and skip[-1] and stores == ["store.gui"]):
            redefine(stores)

    def compat_change_language(language, force=False, rebuild=False):
        skip.append(not rebuild and _old_language_change())
        try:
            return change_language(language, force=force, rebuild=rebuild)
        finally:
            skip.pop()

    renpy.ast.redefine = compat_redefine
    renpy.translation.change_language = compat_change_language
    renpy.exports.change_language = compat_change_language


# Opening a website or a folder. Ren'Py's open_url() tries webbrowser and stays silent
# when there is none, so a link did nothing; Forbidden Fantasy's "deluxe" button ran
# subprocess.Popen(["xdg-open", folder]), and the Switch cannot start processes, so the
# game stopped with an error (run 24). Both show this notice instead.
_OPENERS = {"xdg-open", "open", "explorer", "explorer.exe", "start", "cmd", "cmd.exe"}


def _cannot_open_screen(target="", what="", **kwargs):
    ui, store = renpy.ui, renpy.store
    hide = store.Hide("_rsl_cannot_open")
    ui.add(store.Solid("#000000b0"))
    ui.frame(xalign=0.5, yalign=0.5, xmaximum=1000, padding=(40, 30), background=store.Solid("#1d1e22"))
    ui.vbox(spacing=24)
    if what == "website":
        ui.text(tr("This website cannot be opened on Switch. Open this address on a phone or computer:"),
                substitute=False, color="#f0f1f4", size=28)
    else:
        ui.text(tr("This folder or file can only be opened on a computer:"),
                substitute=False, color="#f0f1f4", size=28)
    ui.text(str(target).replace("{", "{{"), substitute=False, color="#25d0f2", size=26)
    ui.textbutton(tr("OK"), action=hide, xalign=0.5)
    ui.close()
    ui.key("game_menu", action=hide)
    ui.key("rollback", action=hide)


def _cannot_open(target):
    target = str(target)
    _log("rsl: cannot open on the Switch: %s" % target)
    what = "website" if target.lower().startswith(("http:", "https:", "www.")) else "file"
    try:
        renpy.exports.show_screen("_rsl_cannot_open", target=target, what=what)
        renpy.exports.restart_interaction()
    except Exception as e:   # a notice must never stop the game
        _log("rsl: could not show the notice: %r" % e)


def _open_url(url, *args, **kwargs):
    _cannot_open(url)


def _install_open_notice():
    if renpy.display.screen.get_screen_variant("_rsl_cannot_open") is None:   # gone after a reload
        renpy.exports.define_screen("_rsl_cannot_open", _cannot_open_screen, modal="True", zorder="1000")
    renpy.exports.open_url = _open_url
    try:   # never let these stop the bridge from loading
        import subprocess
        import webbrowser
    except Exception as e:
        _log("rsl: no subprocess/webbrowser hooks: %r" % e)
        return
    webbrowser.open = webbrowser.open_new = webbrowser.open_new_tab = lambda url, *a, **k: _open_url(url) or True
    if getattr(subprocess.Popen, "_rsl", False):
        return

    class Popen(subprocess.Popen):
        """Turns "open this folder/link" commands into the notice and behaves as a process
        that already finished; anything else runs (and fails) as before."""
        _rsl = True

        def __init__(self, args, *a, **kw):
            argv = args.split() if isinstance(args, str) else list(args)
            if argv and os.path.basename(str(argv[0])).lower() in _OPENERS:
                _cannot_open(argv[-1] if len(argv) > 1 else argv[0])
                self.args, self.returncode, self.pid = args, 0, None
                self.stdin = self.stdout = self.stderr = None
                self._child_created = self._communication_started = False
                return
            super(Popen, self).__init__(args, *a, **kw)

    subprocess.Popen = Popen


def _close_dying_streams():
    """Ren'Py's audio.quit() stops the thread that calls renpysound.periodic() before it
    fades the channels out, so a stream that ends then stays on the C side's "dying" list
    and its decode thread waits forever (ffmedia decode_thread in SDL_CondWait). On a PC
    the process ends anyway; here the next game runs in the same process, and that
    thread's stack crashed it (hardware runs 22-23). Runs after audio.quit()."""
    try:
        renpy.audio.renpysound.periodic()
        _log("rsl: finished audio streams closed at exit")
    except Exception as e:
        _log("rsl: closing finished audio streams failed: %r" % e)


def install_analysis_cache_check():
    """cache/py3analysis.rpyb ships inside some games and holds cached expression ASTs.
    A cache built by a different Ren'Py/Python than ours can contain ASTs whose end_lineno
    is smaller than their lineno (Z.A.T.O.: 7 entries like `If(flag,Rollback(), None)` with
    lineno 959, end_lineno 1), which CPython 3.12's compile() rejects with
    "ValueError: AST node line range (959, 1) is not valid" the moment a screen is
    prepared - the game cannot start. pyanalysis.load_cache() has no digest check, unlike
    the screens cache. Wrap it: drop every poisoned entry and mark the cache updated, so
    a clean one is saved at exit and the game's own expressions are recompiled."""
    import ast

    import renpy.pyanalysis

    load_cache, ccache = renpy.pyanalysis.load_cache, renpy.pyanalysis.ccache

    def check():
        for cache in (ccache.ast_eval_cache, ccache.ast_exec_cache):
            for key, val in list(cache.items()):
                node = val[0] if isinstance(val, tuple) else val
                if not isinstance(node, ast.AST):
                    continue
                bad = False
                for sub in ast.walk(node):
                    ln, eln = getattr(sub, "lineno", None), getattr(sub, "end_lineno", None)
                    if ln is not None and eln is not None and eln < ln:
                        bad = True
                        break
                if bad:
                    del cache[key]
                    ccache.updated = True

    def compat_load_cache():
        load_cache()
        check()

    renpy.pyanalysis.load_cache = compat_load_cache


def install_archive_listdir():
    """os.listdir() sees only loose files, but the export packs every non-ASCII-named file
    into rsl-nonascii.rpa, because the Switch SD cannot list or create such names
    (hardware run 20). A game that lists such a folder then sees it as empty: Z.A.T.O.'s
    load_fonts() lists tl/chinese/fonts/, finds no fonts, and crashes on the empty map
    (StopIteration) the moment the language changes to Chinese. Union the real listing
    with the members of the loaded archives that live under that folder; names are added,
    never removed, and os.walk (which uses scandir) is untouched.

    Runs from post_import, before the game's init blocks: Z.A.T.O. lists the font folder
    there, long before the display (and the old install point at controller.init) exists.
    The wrapper reads config.gamedir and loader.archives at call time, so it is safe to
    install this early: gamedir is not set yet and archives are indexed lazily on the
    first load, which happens during script load, before init runs."""
    if os.listdir is not _real_listdir:   # post_import also runs after every reload
        return
    import renpy.loader

    cache_sig = [None]
    dir_map = {}

    def _rebuild_dir_map():
        archives = renpy.loader.archives
        sig = (len(archives), tuple((id(idx), len(idx)) for _fn, idx in archives))
        if cache_sig[0] == sig:
            return dir_map
        dir_map.clear()
        for _fn, index in archives:
            for member in index:
                if not member or "/" not in member:
                    continue
                parts = member.split("/")
                for depth in range(1, len(parts)):
                    parent = "/".join(parts[:depth])
                    child = parts[depth]
                    if child:
                        bucket = dir_map.get(parent)
                        if bucket is None:
                            bucket = set()
                            dir_map[parent] = bucket
                        bucket.add(child)
        cache_sig[0] = sig
        return dir_map

    def listdir(path):
        entries = _real_listdir(path)
        gamedir = getattr(renpy.config, "gamedir", None)
        if not gamedir:
            return entries
        try:
            rel = os.path.relpath(path, gamedir).replace(os.sep, "/")
        except ValueError:
            return entries
        if rel in (".", "..") or rel.startswith(".."):
            return entries
        extra = _rebuild_dir_map().get(rel)
        if not extra:
            return entries
        names = set(entries)
        names.update(extra)
        if len(names) != len(entries):
            entries = sorted(names)
        return entries

    os.listdir = listdir


class _NoopRpyWriter(object):
    """Buffers writes to an existing .rpy/.rpym file and skips touching disk if the
    resulting bytes are identical, preserving mtime so Ren'Py does not recompile .rpyc
    on every launch."""

    def __init__(self, path, binary, encoding, errors, newline):
        self._path = path
        self._binary = binary
        self._encoding = encoding or "utf-8"
        self._errors = errors or "strict"
        self._newline = newline
        self._closed = False
        self._buf = io.BytesIO() if binary else io.StringIO()
        self.name = path

    def write(self, data):
        if not self._binary and sys.version_info[0] < 3 and isinstance(data, str):
            data = data.decode(self._encoding, self._errors)
        return self._buf.write(data)

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def flush(self):
        pass

    @property
    def closed(self):
        return self._closed

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._binary:
            new_bytes = self._buf.getvalue()
        else:
            text = self._buf.getvalue()
            if self._newline is None:
                text = text.replace("\n", os.linesep)
            elif self._newline:
                text = text.replace("\n", self._newline)
            new_bytes = text.encode(self._encoding, self._errors)
        try:
            with _real_io_open(self._path, "rb") as rf:
                old_bytes = rf.read()
        except OSError:
            old_bytes = None
        if old_bytes == new_bytes:
            return
        with _real_io_open(self._path, "wb") as wf:
            wf.write(new_bytes)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def __getattr__(self, name):
        return getattr(self._buf, name)


def _should_guard_rpy_write(path, mode):
    if not isinstance(path, _text_type) or not isinstance(mode, str):
        return False
    if "w" not in mode or any(ch in mode for ch in ("a", "+", "x")):
        return False
    low = path.replace("\\", "/").lower()
    if not low.endswith((".rpy", ".rpym")):
        return False
    gamedir = getattr(renpy.config, "gamedir", None)
    if not gamedir:
        return False
    try:
        rel = os.path.relpath(os.path.abspath(path), os.path.abspath(gamedir)).replace(os.sep, "/")
    except ValueError:
        return False
    if rel == ".." or rel.startswith("../"):
        return False
    return os.path.isfile(path)


def install_noop_rpy_write_guard():
    """Guard open()/io.open() against no-op over-writes of existing .rpy/.rpym files
    inside config.gamedir during runtime init (e.g. translation generators)."""
    if getattr(_builtins.open, "_rsl_noop_rpy", False):
        return

    def guarded_open(orig):
        def wrapper(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None, *args, **kwargs):
            if "w" in str(mode) and not args and not kwargs and _should_guard_rpy_write(file, str(mode)):
                return _NoopRpyWriter(file, "b" in str(mode), encoding, errors, newline)
            return orig(file, mode, buffering, encoding, errors, newline, *args, **kwargs) if (
                sys.version_info[0] >= 3 or orig is _real_io_open
            ) else orig(file, mode, buffering)
        wrapper._rsl_noop_rpy = True
        return wrapper

    _builtins.open = guarded_open(_real_builtin_open)
    io.open = guarded_open(_real_io_open)


_real_sorted = None
_real_revertable_sort = None


def install_py2_compat():
    """Accept Python 2's cmp= argument on RevertableList.sort() and sorted(), converting it
    via functools.cmp_to_key(). Idempotent across reload_all()."""
    if sys.version_info[0] < 3:
        return
    import builtins
    import functools
    import renpy.revertable

    global _real_sorted, _real_revertable_sort

    def _with_cmp(args, kwargs, sorted_call=False):
        kw = dict(kwargs)
        cmp_fn = kw.pop("cmp", None)
        if cmp_fn is None and sorted_call and len(args) == 2 and callable(args[1]) and "key" not in kw:
            cmp_fn = args[1]
            args = (args[0],)
        elif cmp_fn is None and not sorted_call and len(args) == 1 and callable(args[0]) and "key" not in kw:
            cmp_fn = args[0]
            args = ()
        if cmp_fn is not None:
            ck = functools.cmp_to_key(cmp_fn)
            orig_key = kw.get("key")
            if orig_key is not None:
                kw["key"] = lambda x, _k=orig_key, _c=ck: _c(_k(x))
            else:
                kw["key"] = ck
        return args, kw

    if _real_sorted is None:
        _real_sorted = builtins.sorted

        def compat_sorted(*args, **kwargs):
            if "cmp" in kwargs or (len(args) == 2 and callable(args[1]) and "key" not in kwargs):
                args, kwargs = _with_cmp(args, kwargs, sorted_call=True)
            return _real_sorted(*args, **kwargs)

        builtins.sorted = compat_sorted

    rlist = renpy.revertable.RevertableList
    if not getattr(rlist.sort, "_rsl_cmp", False):
        _real_revertable_sort = rlist.sort

        def compat_sort(self, *args, **kwargs):
            if "cmp" in kwargs or (len(args) == 1 and callable(args[0]) and "key" not in kwargs):
                args, kwargs = _with_cmp(args, kwargs, sorted_call=False)
            return _real_revertable_sort(self, *args, **kwargs)

        compat_sort._rsl_cmp = True
        rlist.sort = compat_sort


class _RefreshInfoProxy(object):
    """Wraps pygame's VideoInfo so Ren'Py sees 120 Hz on Switch 2 instead of
    SDL2's hardcoded 60 Hz, letting select_framerate() compute 8.33 ms frames."""

    def __init__(self, info, hz):
        self._info = info
        self.refresh_rate = hz

    def __getattr__(self, name):
        return getattr(self._info, name)

    def __repr__(self):
        return repr(self._info)


_target_hz = 120 if os.environ.get("RSL_SWITCH2_120HZ") == "1" else 60


def get_target_hz():
    return _target_hz


def set_target_hz(hz):
    global _target_hz
    hz = 120 if int(hz) >= 120 else 60
    _target_hz = hz
    os.environ["RSL_SWITCH2_120HZ"] = "1" if hz >= 120 else "0"
    try:
        import _rslnx
        if hasattr(_rslnx, "set_refresh_rate"):
            _rslnx.set_refresh_rate(hz)
    except Exception as e:
        _log("rsl: set_refresh_rate failed: %r" % e)
    draw = getattr(renpy.display, "draw", None)
    if draw is not None and hasattr(draw, "select_framerate"):
        try:
            draw.select_framerate()
        except Exception:
            pass
    return _target_hz


def install_high_refresh():
    """On Switch 2, report _target_hz (default 120 Hz, live-switchable to 60 Hz)
    from renpy.display.get_info() so GL2Draw.select_framerate() paces accurately."""
    orig = getattr(renpy.display, "get_info", None)
    if orig is None or getattr(orig, "_rsl_120hz", False):
        return

    def get_info_hz():
        info = orig()
        if info is None:
            return info
        return _RefreshInfoProxy(info, _target_hz)

    get_info_hz._rsl_120hz = True
    renpy.display.get_info = get_info_hz


SWITCH_HISTORY_LIMIT = 60


def trim_history(limit=SWITCH_HISTORY_LIMIT):
    """Trim renpy.store._history_list in place so Ren'Py's non-virtualized
    history viewport renders at most `limit` dialogue entries instead of
    rasterizing 250+ Text displayables in a single frame on Switch."""
    try:
        store = getattr(renpy, "store", None)
        hl = getattr(store, "_history_list", None) if store is not None else None
        if hl is not None and len(hl) > limit:
            del hl[:-limit]
            return True
    except Exception:
        pass
    return False


def install_switch2_perf():
    """Tune Ren'Py's image cache, movie mipmaps, history cap, and statement
    prediction for Switch 2's large RAM (~6-8 GiB) so heavy 1080p games like
    Eternum avoid repeated SD reads and long history-screen stalls.
    Must re-run renpy.display.im.cache.init() because renpy/main.py already
    computed cache_limit before Interface.start() -> controller.init()."""
    try:
        import _rslnx
        _used, total = _rslnx.memory()
    except Exception:
        total = 0
    total_mib = total >> 20
    cfg = renpy.config
    if total_mib >= 4096:
        cur_mb = getattr(cfg, "image_cache_size_mb", 300) or 300
        if cur_mb < 1200:
            cfg.image_cache_size_mb = 1200
            cfg.image_cache_size = None
        if getattr(cfg, "predict_statements", 32) < 64:
            cfg.predict_statements = 64
        cfg.predict_screens = True

    cur_hist = getattr(cfg, "history_length", None)
    if isinstance(cur_hist, int) and cur_hist > SWITCH_HISTORY_LIMIT:
        cfg.history_length = SWITCH_HISTORY_LIMIT
    if hasattr(cfg, "mipmap_movies"):
        cfg.mipmap_movies = False
    after_load = getattr(cfg, "after_load_callbacks", None)
    if isinstance(after_load, list) and trim_history not in after_load:
        after_load.append(trim_history)
    trim_history()

    active_limit_mb = -1
    try:
        im_cache = renpy.display.im.cache
        im_cache.init()
        active_limit_mb = int((im_cache.cache_limit * 4) >> 20)
    except Exception as e:
        _log("rsl: im.cache.init() failed: %r" % e)

    gl_ps = "?"
    try:
        prefs = getattr(renpy.game, "preferences", None)
        if prefs is not None and hasattr(prefs, "gl_powersave"):
            if prefs.gl_powersave == "auto":
                prefs.gl_powersave = True
            gl_ps = prefs.gl_powersave
    except Exception:
        pass

    _log(
        "rsl: Switch 2 perf tuned: mem=%d MiB, image_cache=%s MB (active limit=%d MB), predict=%s, history=%s, mipmap_movies=%s, gl_powersave=%s"
        % (
            total_mib,
            getattr(cfg, "image_cache_size_mb", "?"),
            active_limit_mb,
            getattr(cfg, "predict_statements", "?"),
            getattr(cfg, "history_length", "?"),
            getattr(cfg, "mipmap_movies", "?"),
            gl_ps,
        )
    )


def get_perf_stats():
    """Return live runtime performance numbers for the in-game overlay."""
    import time

    cache_used_mb = 0
    cache_limit_mb = getattr(renpy.config, "image_cache_size_mb", 300) or 300
    cache_count = 0
    try:
        im_cache = renpy.display.im.cache
        cache_used_mb = int((im_cache.get_total_size() * 4) >> 20)
        if getattr(im_cache, "cache_limit", 0) > 0:
            cache_limit_mb = int((im_cache.cache_limit * 4) >> 20)
        cache_count = len(im_cache.cache)
    except Exception:
        pass

    fps = None
    idle = False
    try:
        iface = renpy.display.interface
        ft = getattr(iface, "frame_times", None) if iface is not None else None
        if ft:
            now = time.time()
            if now - ft[-1] > 0.6:
                idle = True
            elif len(ft) >= 2:
                span = ft[-1] - ft[0]
                if span > 0.001:
                    fps = (len(ft) - 1) / span
    except Exception:
        pass

    return {
        "cache_used_mb": cache_used_mb,
        "cache_limit_mb": cache_limit_mb,
        "cache_count": cache_count,
        "fps": fps,
        "idle": idle,
    }


class _NativeWindowProxy(object):
    """Wraps pygame's Window so resize() never calls SDL_SetWindowFullscreen
    (unimplemented in Switch SDL2, which desyncs glViewport from the nwindow
    EGLSurface and crops to the bottom-left corner) or shrinks below native
    screen size."""

    def __init__(self, win, size_fn):
        self._win = win
        self._size_fn = size_fn

    def resize(self, size, opengl=False, fullscreen=None, maximized=None):
        return self._win.resize(self._size_fn(), opengl=opengl, fullscreen=False, maximized=False)

    def __getattr__(self, name):
        return getattr(self._win, name)


def install_native_window():
    """On Switch, SDL2 implements SWITCH_SetWindowSize (recreating the nwindow
    and EGLSurface) but NOT SWITCH_SetWindowFullscreen. Toggling fullscreen
    updates SDL's logical size to 1920x1080 while leaving the EGLSurface at
    the smaller windowed size (e.g. 1739x978), showing only the bottom-left
    portion. Force set_mode() and Window.resize() to always use the exact
    native display resolution without SDL_WINDOW_FULLSCREEN_DESKTOP."""
    try:
        import renpy.pygame.display as disp
        import renpy.pygame as pg
    except ImportError:
        import pygame_sdl2.display as disp
        import pygame_sdl2 as pg

    if getattr(disp.set_mode, "_rsl_native", False):
        return

    orig_set_mode = disp.set_mode
    orig_get_window = disp.get_window
    fs_mask = (
        getattr(pg, "WINDOW_FULLSCREEN_DESKTOP", 0)
        | getattr(pg, "WINDOW_FULLSCREEN", 0)
        | getattr(pg, "WINDOW_MAXIMIZED", 0)
    )

    def native_size():
        try:
            info = disp.Info()
            if info.current_w > 0 and info.current_h > 0:
                return (info.current_w, info.current_h)
        except Exception:
            pass
        return (1920, 1080) if os.environ.get("RSL_SWITCH2_120HZ") == "1" else (1280, 720)

    def compat_set_mode(resolution=(0, 0), flags=0, depth=0, pos=None):
        size = native_size()
        clean_flags = flags & ~fs_mask
        if pos is None:
            return orig_set_mode(size, clean_flags, depth)
        return orig_set_mode(size, clean_flags, depth, pos=pos)

    def compat_get_window():
        win = orig_get_window()
        return _NativeWindowProxy(win, native_size) if win is not None else None

    compat_set_mode._rsl_native = True
    compat_get_window._rsl_native = True
    disp.set_mode = compat_set_mode
    disp.get_window = compat_get_window


def install_display():
    """Runs from rsl_bridge's display setup, once the game's config exists."""
    install_native_window()
    install_high_refresh()
    install_switch2_perf()
    draw = getattr(renpy.display, "draw", None)
    if draw is not None and hasattr(draw, "select_framerate"):
        try:
            draw.select_framerate()
        except Exception:
            pass
    _install_open_notice()
    if _close_dying_streams not in renpy.config.python_exit_callbacks:
        renpy.config.python_exit_callbacks.append(_close_dying_streams)
