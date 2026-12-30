/* _rslnx: Switch facts, controller input, Joy-Con 2 / USB mouse, multi-touch
 * gestures, live telemetry and display rate control for the Python bridge
 * (runtime/renpy/boot/rsl_bridge.py). */
#include "runtime.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#include <SDL2/SDL.h>

#include "input.h"
#include "input_config.h"
#include "input_switch.h"
#include "log.h"

/* ---- controller, mouse, and multi-touch state shared with Python ---- */

static rsl_input g_in;
static PadState g_pad;
static uint32_t g_pad_sig, g_last_ms;
static volatile bool g_input_reset;
static bool g_log_input;

#ifdef __SWITCH2__
static PadPointer g_pointer;
static bool g_pointer_ready;
#define MOUSE_AREA_W 1920
#define MOUSE_AREA_H 1080
#else
#define MOUSE_AREA_W 1280
#define MOUSE_AREA_H 720
#endif

static bool g_usb_mouse_inited;
static u64 g_usb_mouse_sample;
static u32 g_usb_mouse_buttons_old;
static float g_mouse_x = 0.5f, g_mouse_y = 0.5f;

/* Multi-touch gesture tracker (2-finger tap = menu, 3-finger tap = hide UI). */
static int g_mt_max_fingers;
static uint32_t g_mt_start_ms;
static float g_mt_x0, g_mt_y0;
static float g_mt_max_drag;

static uint32_t now_ms(void)
{
    return (uint32_t)(armTicksToNs(armGetSystemTick()) / 1000000ULL);
}

void on_applet(AppletHookType hook, void *param)
{
    (void)param;
    if (hook == AppletHookType_OnFocusState || hook == AppletHookType_OnResume) {
        rsl_log("applet event %d: input reset", (int)hook);
        g_input_reset = true;
    }
}

#define GLOBAL_CONTROLS ROOT "/config/controller/global.json"
static char g_controls_path[512] = GLOBAL_CONTROLS;   /* the profile this game loaded */

void load_controls(const char *game_id)
{
    char *path = g_controls_path, err[256];
    struct stat st;
    snprintf(path, sizeof g_controls_path, ROOT "/config/controller/games/%s.json", game_id);
    if (stat(path, &st) != 0)
        snprintf(path, sizeof g_controls_path, GLOBAL_CONTROLS);
    rsl_input_config cfg;
    rsl_load_result r = rsl_config_load(path, &cfg, err, sizeof err);
    rsl_log("controls %s: %s%s%s", path,
            r == RSL_LOAD_OK ? "loaded" : r == RSL_LOAD_BACKUP ? "loaded backup" : "defaults",
            err[0] ? " - " : "", err);
    rsl_input_init(&g_in, &cfg);
    rsl_switch_input_init(&g_pad);
    g_log_input = getenv("RSL_LOG_INPUT") != NULL;
    g_last_ms = now_ms();
    g_mt_max_fingers = 0;
    g_mt_max_drag = 0.0f;

    hidInitializeMouse();
    g_usb_mouse_inited = true;
    g_usb_mouse_sample = 0;
    g_usb_mouse_buttons_old = 0;

#ifdef __SWITCH2__
    if (!g_pointer_ready) {
        Result pr = padPointerInitialize(&g_pointer, MOUSE_AREA_W, MOUSE_AREA_H);
        g_pointer_ready = R_SUCCEEDED(pr);
        rsl_log("mouse: Joy-Con 2 PadPointer init: 0x%x", (unsigned)pr);
    }
#endif
}

void unload_controls(void)
{
#ifdef __SWITCH2__
    if (g_pointer_ready) {
        padPointerExit(&g_pointer);
        g_pointer_ready = false;
        rsl_log("mouse: Joy-Con 2 PadPointer closed");
    }
#endif
}

/* ---- _rslnx ---- */

static PyObject *nx_memory(PyObject *self, PyObject *unused)
{
    (void)self; (void)unused;
    u64 total = 0, used = 0;
    svcGetInfo(&total, InfoType_TotalMemorySize, CUR_PROCESS_HANDLE, 0);
    svcGetInfo(&used, InfoType_UsedMemorySize, CUR_PROCESS_HANDLE, 0);
    return Py_BuildValue("KK", (unsigned long long)used, (unsigned long long)total);
}

static PyObject *nx_applet_type(PyObject *self, PyObject *unused)
{
    (void)self; (void)unused;
    return PyLong_FromLong(appletGetAppletType());
}

static float read_temp_c(TsDeviceCode code, TsLocation legacy)
{
    TsSession s;
    float t = -1.0f;
    if (R_SUCCEEDED(tsOpenSession(&s, code))) {
        if (R_FAILED(tsSessionGetTemperature(&s, &t)))
            t = -1.0f;
        tsSessionClose(&s);
    } else {
        s32 mc = 0;
        if (R_SUCCEEDED(tsGetTemperatureMilliC(legacy, &mc)))
            t = mc / 1000.0f;
    }
    return t;
}

static PyObject *nx_telemetry(PyObject *self, PyObject *unused)
{
    (void)self; (void)unused;
    float soc = read_temp_c(TsDeviceCode_LocationExternal, TsLocation_External);
    float pcb = read_temp_c(TsDeviceCode_LocationInternal, TsLocation_Internal);
    u32 battery = 0;
    int bat = R_SUCCEEDED(psmGetBatteryChargePercentage(&battery)) ? (int)battery : -1;
    return Py_BuildValue("(ffi)", soc, pcb, bat);
}

static PyObject *nx_set_refresh_rate(PyObject *self, PyObject *arg)
{
    (void)self;
    long hz = PyLong_AsLong(arg);
    if (hz == -1 && PyErr_Occurred())
        return NULL;
#ifdef __SWITCH2__
    bool high = hz >= 120;
    Result fr = nwindowSetFrameRates(nwindowGetDefault(), high ? 120 : 60, 60, high);
    rsl_log("display: set_refresh_rate(%ld) -> 0x%x", hz, (unsigned)fr);
    return PyBool_FromLong(R_SUCCEEDED(fr));
#else
    (void)hz;
    Py_RETURN_FALSE;
#endif
}

static PyObject *nx_cursor_speed(PyObject *self, PyObject *args)
{
    (void)self;
    float val = -1.0f;
    if (!PyArg_ParseTuple(args, "|f", &val))
        return NULL;
    if (val > 0.0f) {
        if (val < 0.2f) val = 0.2f;
        if (val > 2.5f) val = 2.5f;
        g_in.cfg.cursor_speed = val;
    }
    return PyFloat_FromDouble((double)g_in.cfg.cursor_speed);
}

/* The emergency combo in a game also saves the defaults, to this game's profile and to the
 * loader's global.json: a reset that lasted only until the loader came back left the same
 * unusable mapping there (user report, run 26). rsl_config_save keeps each old file as .bak. */
static void save_reset_controls(const rsl_input_config *cfg)
{
    const char *paths[2] = { g_controls_path, strcmp(g_controls_path, GLOBAL_CONTROLS) ? GLOBAL_CONTROLS : NULL };
    for (int i = 0; i < 2 && paths[i]; i++) {
        char err[256] = "";
        bool ok = rsl_config_save(paths[i], cfg, err, sizeof err);
        rsl_log("emergency reset saved to %s: %s%s", paths[i], ok ? "ok" : "failed - ", ok ? "" : err);
    }
}

/* Only log emergency resets by default (set RSL_LOG_INPUT=1 to log every press).
 * Avoids writing thousands of tiny lines to the SD card during normal reading. */
static void log_input_events(const rsl_input *in)
{
    for (int i = 0; i < in->event_count; i++) {
        const rsl_event *e = &in->events[i];
        if (e->type == RSL_EV_EMERGENCY) {
            rsl_log("input: emergency combo, default controls restored");
            save_reset_controls(&in->cfg);
        } else if (g_log_input && e->type == RSL_EV_ACTION_DOWN) {
            char names[96] = "";
            size_t n = 0;
            uint32_t mask = in->pressed_buttons & in->cfg.bindings[e->action];
            for (int b = 0; b < RSL_BTN_COUNT && n < sizeof names; b++)
                if (mask & (1u << b))
                    n += snprintf(names + n, sizeof names - n, "%s%s", n ? "+" : "", rsl_button_names[b]);
            rsl_log("input: %s (%s)", rsl_action_names[e->action], n ? names : "held");
        }
    }
}

/* -> ([(kind, action), ...], cursor_x, cursor_y, cursor_moved)
 * kind: 0 down, 1 up, 2 repeat, 3 emergency combo. Cursor is normalised. */
static PyObject *nx_input_poll(PyObject *self, PyObject *unused)
{
    (void)self; (void)unused;
    uint32_t now = now_ms();
    float dt = (float)(now - g_last_ms) / 1000.0f;
    g_last_ms = now;
    rsl_raw_input raw;
    rsl_switch_input_read(&g_pad, &raw);
#ifdef __SWITCH2__
    if (g_pointer_ready) {
        padPointerUpdate(&g_pointer, &g_pad);
        /* While a Joy-Con 2 is engaged as a desktop mouse, its shoulder/trigger
         * buttons act as mouse buttons; suppress them from firing pad rollback/skip. */
        if (g_pointer.engaged) {
            if (g_pointer.side == PadPointerSide_Right)
                raw.buttons &= ~((1u << RSL_BTN_R) | (1u << RSL_BTN_ZR));
            else if (g_pointer.side == PadPointerSide_Left)
                raw.buttons &= ~((1u << RSL_BTN_L) | (1u << RSL_BTN_ZL));
        }
    }
#endif
    uint32_t sig = rsl_switch_pad_signature(&g_pad);
    if (sig != g_pad_sig) {
        rsl_log("controller change: style 0x%x -> 0x%x", (unsigned)g_pad_sig, (unsigned)sig);
        g_pad_sig = sig;
        g_input_reset = true;
    }
    if (g_input_reset) {
        g_input_reset = false;
        rsl_input_reset(&g_in, raw.buttons);
    }
    rsl_input_update(&g_in, &raw, now, dt > 0.1f ? 0.1f : dt);
    log_input_events(&g_in);

    PyObject *events = PyList_New(g_in.event_count);
    if (!events)
        return NULL;
    for (int i = 0; i < g_in.event_count; i++) {
        PyObject *ev = Py_BuildValue("(is)", (int)g_in.events[i].type, rsl_action_names[g_in.events[i].action]);
        if (!ev) {
            Py_DECREF(events);
            return NULL;
        }
        PyList_SET_ITEM(events, i, ev);
    }
    return Py_BuildValue("(Nffi)", events, g_in.cursor_x, g_in.cursor_y, (int)g_in.cursor_moved);
}

/* -> (engaged, x_norm, y_norm, moved, buttons_cur, buttons_down, buttons_up, wheel_y)
 * Combines Switch 2 Joy-Con 2 PadPointer (Nmouse) and standard USB/BT HidMouse. */
static PyObject *nx_mouse_poll(PyObject *self, PyObject *unused)
{
    (void)self; (void)unused;
    int engaged = 0;
    int moved = 0;
    u32 btn_cur = 0, btn_down = 0, btn_up = 0;
    s32 wheel_y = 0;

#ifdef __SWITCH2__
    if (g_pointer_ready && g_pointer.active) {
        engaged = g_pointer.engaged ? 1 : 0;
        if (g_pointer.delta_x != 0 || g_pointer.delta_y != 0) {
            g_mouse_x = (float)g_pointer.x / (float)(MOUSE_AREA_W - 1);
            g_mouse_y = (float)g_pointer.y / (float)(MOUSE_AREA_H - 1);
            if (g_mouse_x < 0.0f) g_mouse_x = 0.0f;
            if (g_mouse_x > 1.0f) g_mouse_x = 1.0f;
            if (g_mouse_y < 0.0f) g_mouse_y = 0.0f;
            if (g_mouse_y > 1.0f) g_mouse_y = 1.0f;
            g_in.cursor_x = g_mouse_x;
            g_in.cursor_y = g_mouse_y;
            moved = 1;
        }
        btn_cur |= padPointerGetButtons(&g_pointer);
        btn_down |= padPointerGetButtonsDown(&g_pointer);
        btn_up |= padPointerGetButtonsUp(&g_pointer);
        wheel_y += g_pointer.wheel_delta_y;
    }
#endif

    if (g_usb_mouse_inited) {
        HidMouseState ms = {0};
        if (hidGetMouseStates(&ms, 1) > 0 && (ms.attributes & HidMouseAttribute_IsConnected)) {
            if (ms.sampling_number != g_usb_mouse_sample) {
                g_usb_mouse_sample = ms.sampling_number;
                if (ms.delta_x != 0 || ms.delta_y != 0) {
                    g_mouse_x = (float)ms.x / (float)(MOUSE_AREA_W - 1);
                    g_mouse_y = (float)ms.y / (float)(MOUSE_AREA_H - 1);
                    if (g_mouse_x < 0.0f) g_mouse_x = 0.0f;
                    if (g_mouse_x > 1.0f) g_mouse_x = 1.0f;
                    if (g_mouse_y < 0.0f) g_mouse_y = 0.0f;
                    if (g_mouse_y > 1.0f) g_mouse_y = 1.0f;
                    g_in.cursor_x = g_mouse_x;
                    g_in.cursor_y = g_mouse_y;
                    moved = 1;
                    engaged = 1;
                }
                u32 cur = ms.buttons;
                btn_cur |= cur;
                btn_down |= (~g_usb_mouse_buttons_old & cur);
                btn_up |= (g_usb_mouse_buttons_old & ~cur);
                g_usb_mouse_buttons_old = cur;
                wheel_y += ms.wheel_delta_y;
                if (cur || ms.wheel_delta_y)
                    engaged = 1;
            }
        }
    }

    return Py_BuildValue("(iffiIIIi)", engaged, g_mouse_x, g_mouse_y, moved,
                         (unsigned int)btn_cur, (unsigned int)btn_down, (unsigned int)btn_up,
                         (int)wheel_y);
}

/* Returns 0 (none), 2 (two-finger tap -> menu), or 3 (three-finger tap -> hide UI). */
static PyObject *nx_touch_gesture(PyObject *self, PyObject *unused)
{
    (void)self; (void)unused;
    HidTouchScreenState ts = {0};
    int count = (hidGetTouchScreenStates(&ts, 1) > 0) ? (int)ts.count : 0;
    int fired = 0;

    if (count >= 2) {
        float ax = 0.0f, ay = 0.0f;
        for (int i = 0; i < count; i++) {
            ax += (float)ts.touches[i].x;
            ay += (float)ts.touches[i].y;
        }
        ax /= (float)count;
        ay /= (float)count;
        if (g_mt_max_fingers == 0) {
            g_mt_start_ms = now_ms();
            g_mt_x0 = ax;
            g_mt_y0 = ay;
            g_mt_max_drag = 0.0f;
        } else {
            float dx = ax - g_mt_x0;
            float dy = ay - g_mt_y0;
            float dist = sqrtf(dx * dx + dy * dy);
            if (dist > g_mt_max_drag)
                g_mt_max_drag = dist;
        }
        if (count > g_mt_max_fingers)
            g_mt_max_fingers = count;
    } else if (count == 0 && g_mt_max_fingers >= 2) {
        uint32_t elapsed = now_ms() - g_mt_start_ms;
        if (elapsed <= 480 && g_mt_max_drag <= 90.0f) {
            if (g_mt_max_fingers == 2)
                fired = 2;
            else if (g_mt_max_fingers >= 3)
                fired = 3;
        }
        g_mt_max_fingers = 0;
        g_mt_max_drag = 0.0f;
    }
    return PyLong_FromLong(fired);
}

static PyObject *nx_cursor_visible(PyObject *self, PyObject *unused)
{
    (void)self; (void)unused;
    return PyBool_FromLong(g_in.cfg.cursor_visible);
}

/* Block until an SDL event is pending or `ms` pass, without holding the GIL. */
static PyObject *nx_wait_event(PyObject *self, PyObject *arg)
{
    (void)self;
    long ms = PyLong_AsLong(arg);
    if (ms == -1 && PyErr_Occurred())
        return NULL;
    Py_BEGIN_ALLOW_THREADS
    SDL_WaitEventTimeout(NULL, (int)ms);
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

/* The full Switch keyboard, a library applet with its own text box so the
 * player sees what they type, started from `initial`. SDL's inline keyboard
 * has no text box and sends nothing until Submit (hardware run 16). Blocks
 * with the GIL released; returns the text, or None if cancelled. */
static PyObject *nx_keyboard(PyObject *self, PyObject *args)
{
    (void)self;
    const char *initial, *guide;
    int maxlen;
    if (!PyArg_ParseTuple(args, "ssi", &initial, &guide, &maxlen))
        return NULL;
    char out[1024] = { 0 };
    SwkbdConfig kbd;
    Result rc;
    Py_BEGIN_ALLOW_THREADS
    rc = swkbdCreate(&kbd, 0);
    if (R_SUCCEEDED(rc)) {
        swkbdConfigMakePresetDefault(&kbd);
        swkbdConfigSetType(&kbd, SwkbdType_All);   /* allow CJK / Chinese IME alongside QWERTY */
        swkbdConfigSetDicFlag(&kbd, 1);            /* enable system dictionary for Pinyin/IME */
        swkbdConfigSetInitialText(&kbd, initial);
        swkbdConfigSetInitialCursorPos(&kbd, 1);   /* end of the text */
        if (guide[0])
            swkbdConfigSetGuideText(&kbd, guide);
        if (maxlen > 0)
            swkbdConfigSetStringLenMax(&kbd, (u32)maxlen);
        rc = swkbdShow(&kbd, out, sizeof out);
        swkbdClose(&kbd);
    }
    Py_END_ALLOW_THREADS
    rsl_log("keyboard: %s (0x%x)", R_SUCCEEDED(rc) ? "OK" : "cancelled or failed", (unsigned)rc);
    if (R_FAILED(rc))
        Py_RETURN_NONE;
    return PyUnicode_DecodeUTF8(out, (Py_ssize_t)strlen(out), "replace");
}

static PyObject *nx_monotonic(PyObject *self, PyObject *unused)
{
    (void)self; (void)unused;
    return PyFloat_FromDouble((double)armTicksToNs(armGetSystemTick()) / 1e9);
}

static PyMethodDef nx_methods[] = {
    { "memory", nx_memory, METH_NOARGS, "(used, total) process memory in bytes" },
    { "applet_type", nx_applet_type, METH_NOARGS, "libnx AppletType (0 = application)" },
    { "telemetry", nx_telemetry, METH_NOARGS, "(soc_c, board_c, battery_pct)" },
    { "set_refresh_rate", nx_set_refresh_rate, METH_O, "Switch 2 display rate: 120 (VRR) or 60" },
    { "cursor_speed", nx_cursor_speed, METH_VARARGS, "get or set virtual cursor speed (screens/s)" },
    { "input_poll", nx_input_poll, METH_NOARGS, "read controllers: (events, cursor_x, cursor_y, moved)" },
    { "mouse_poll", nx_mouse_poll, METH_NOARGS, "read Joy-Con 2 / USB mouse state" },
    { "touch_gesture", nx_touch_gesture, METH_NOARGS, "multi-touch gesture: 0, 2 (menu), 3 (hide ui)" },
    { "cursor_visible", nx_cursor_visible, METH_NOARGS, "virtual cursor enabled in the mapping" },
    { "wait_event", nx_wait_event, METH_O, "wait up to ms for an SDL event (GIL released)" },
    { "keyboard", nx_keyboard, METH_VARARGS, "keyboard(initial, guide, maxlen): typed text or None" },
    { "monotonic", nx_monotonic, METH_NOARGS, "monotonic seconds from system tick" },
    { NULL, NULL, 0, NULL },
};

#if PY_MAJOR_VERSION >= 3
static struct PyModuleDef nx_module = {
    PyModuleDef_HEAD_INIT,
    .m_name = "_rslnx",
    .m_size = -1,
    .m_methods = nx_methods,
};

PyObject *PyInit__rslnx(void)
{
    return PyModule_Create(&nx_module);
}
#else
void init_rslnx(void)
{
    Py_InitModule("_rslnx", nx_methods);
}
#endif
