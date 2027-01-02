/* Input and navigation: each frame's controller input through the mapping
 * engine, and what each action does on each screen. */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#include <switch.h>

#include "input.h"
#include "input_switch.h"
#include "launcher.h"
#include "log.h"
#include "ui.h"

void status(status_kind kind, const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(g.status, sizeof g.status, rsl_ui_tr(fmt), ap);
    va_end(ap);
    g.status_kind = kind;
    rsl_log("%s", g.status);
}

const char *pad_desc(void)
{
    u32 s = padGetStyleSet(&m.pad);
    return s & HidNpadStyleTag_NpadHandheld ? "Handheld" :
           s & HidNpadStyleTag_NpadFullKey ? "Pro Controller" :
           s & HidNpadStyleTag_NpadJoyDual ? "Joy-Con pair" :
           s & HidNpadStyleTag_NpadJoyLeft ? "Left Joy-Con" :
           s & HidNpadStyleTag_NpadJoyRight ? "Right Joy-Con" : "Controller";
}

/* Every screen opens with its first item focused. */
void go(screen_id s)
{
    g.screen = s;
    g.sel = 0;
    g.capture = -1;
    g.status[0] = '\0';
    g.menu_open = g.dialog_open = false;
    g.dialog_kind = DLG_NONE;
    g.dialog_sel = 0;
}

void go_library(void)
{
    go(SCR_LIBRARY);
    g.sel = m.lib_sel < g.game_count ? m.lib_sel : 0;
}

static void menu_action(rsl_action a)
{
    switch (a) {
    case RSL_ACT_UP: g.menu_sel = (g.menu_sel + MENU_COUNT - 1) % MENU_COUNT; break;
    case RSL_ACT_DOWN: g.menu_sel = (g.menu_sel + 1) % MENU_COUNT; break;
    case RSL_ACT_BACK:
    case RSL_ACT_GAME_MENU: g.menu_open = false; break;
    case RSL_ACT_CONFIRM:
        m.lib_sel = g.sel;
        switch (g.menu_sel) {
        case MENU_FTP: open_ftp(); break;
        case MENU_MTP: open_mtp(); break;
        case MENU_REMAP: open_remap(GLOBAL_CFG, rsl_ui_tr("Global"), false, SCR_LIBRARY); break;
        case MENU_TEST: go(SCR_TEST); break;
        case MENU_LAYOUT:
            go(SCR_LAYOUT);
            g.sel = m.layout_col = g.layout;
            m.theme_col = g.theme % THEME_COLS;
            break;
        case MENU_HELP: go(SCR_HELP); break;
        case MENU_DIAG: go(SCR_DIAG); break;
        default: m.quit = true; break;
        }
        break;
    default:
        break;
    }
}

/* Row: one line, left/right. Grid: COLS per row. Both stop at
 * their edges. */
static void library_action(rsl_action a)
{
    int n = g.game_count, step = g.layout == LAYOUT_GRID ? COLS : 0;
    if (g.menu_open) {
        menu_action(a);
        return;
    }
    if (a == RSL_ACT_GAME_MENU) {
        g.menu_open = true;
        g.menu_sel = 0;
        return;
    }
    if (!n)
        return;
    switch (a) {
    case RSL_ACT_LEFT: if (g.sel > 0) g.sel--; break;
    case RSL_ACT_RIGHT: if (g.sel < n - 1) g.sel++; break;
    case RSL_ACT_UP: if (step && g.sel >= step) g.sel -= step; break;
    case RSL_ACT_DOWN:
        if (step && g.sel / step < (n - 1) / step)
            g.sel = g.sel + step < n ? g.sel + step : n - 1;
        break;
    case RSL_ACT_CONFIRM:
        m.lib_sel = g.game = g.sel;
        go(SCR_DETAIL);
        break;
    case RSL_ACT_HIDE_UI:
        if (g.info[g.sel].is_zip) {
            status(ST_INFO, rsl_ui_tr("Unpack this game before configuring controls or cover."));
            break;
        }
        m.lib_sel = g.sel;
        game_controls(g.sel, SCR_LIBRARY);
        break;
    default:
        break;
    }
}

/* The Layout page: 2 library layout cards on top, 2x3 paired theme cards below. */
static void layout_action(rsl_action a)
{
    const char *key, *name;
    int s = g.sel;
    bool layout = s < LAYOUT_COUNT;
    int t_idx = s - SET_THEME;
    int t_row = layout ? -1 : t_idx / THEME_COLS;
    int t_col = layout ? 0 : t_idx % THEME_COLS;
    if (layout)
        m.layout_col = s;
    else
        m.theme_col = t_col;

    switch (a) {
    case RSL_ACT_LEFT:
        if (layout && s > 0)
            g.sel--;
        else if (!layout && t_col > 0)
            g.sel--;
        break;
    case RSL_ACT_RIGHT:
        if (layout && s < LAYOUT_COUNT - 1)
            g.sel++;
        else if (!layout && t_col < THEME_COLS - 1 && s + 1 < SET_COUNT)
            g.sel++;
        break;
    case RSL_ACT_UP:
        if (t_row == 0)
            g.sel = m.layout_col;
        else if (t_row > 0)
            g.sel = s - THEME_COLS;
        break;
    case RSL_ACT_DOWN:
        if (layout)
            g.sel = SET_THEME + m.theme_col;
        else if (s + THEME_COLS < SET_COUNT)
            g.sel = s + THEME_COLS;
        break;
    case RSL_ACT_CONFIRM:
        if (layout) {
            g.layout = s;
        } else {
            g.theme = t_idx;
            g.accent = ui_theme_accent(g.theme);
            ui_theme_info(g.theme, &key, &name);
            status(ST_OK, rsl_ui_tr("Theme: %s."), rsl_ui_tr(name));
        }
        save_settings();
        break;
    case RSL_ACT_BACK:
        go_library();
        break;
    default:
        break;
    }
}

static void on_action(rsl_action a)
{
    switch (g.screen) {
    case SCR_LIBRARY:
        library_action(a);
        break;
    case SCR_DETAIL:
        if (g.dialog_open) {
            if (g.dialog_kind == DLG_DELETE) {
                if (a == RSL_ACT_LEFT)
                    g.dialog_sel = DEL_CANCEL;
                else if (a == RSL_ACT_RIGHT)
                    g.dialog_sel = DEL_CONFIRM;
                else if (a == RSL_ACT_BACK) {
                    g.dialog_open = false;
                    g.dialog_kind = DLG_NONE;
                } else if (a == RSL_ACT_CONFIRM) {
                    int choice = g.dialog_sel;
                    g.dialog_open = false;
                    g.dialog_kind = DLG_NONE;
                    if (choice == DEL_CONFIRM)
                        delete_game(g.game);
                }
            } else if (a == RSL_ACT_CONFIRM || a == RSL_ACT_BACK) {
                g.dialog_open = false;
                g.dialog_kind = DLG_NONE;
            }
        } else if (a == RSL_ACT_LEFT || a == RSL_ACT_RIGHT) {   /* Launch is leftmost (0), then Controls (1), Picture (2) */
            if (a == RSL_ACT_LEFT && g.sel > 0)
                g.sel--;
            else if (a == RSL_ACT_RIGHT && g.sel < DETAIL_COUNT - 1)
                g.sel++;
        } else if (a == RSL_ACT_UP || a == RSL_ACT_DOWN) {
            ui_scroll(a == RSL_ACT_DOWN ? 1 : -1);
        } else if (a == RSL_ACT_HIDE_UI) {
            g.dialog_kind = DLG_DELETE;
            g.dialog_sel = DEL_CANCEL;
            g.dialog_open = true;
        } else if (a == RSL_ACT_BACK) {
            go_library();
        } else if (a == RSL_ACT_CONFIRM) {
            if (g.sel == DETAIL_LAUNCH)
                launch(g.game);
            else if (g.info[g.game].is_zip)
                status(ST_INFO, rsl_ui_tr("Unpack this game before configuring controls or cover."));
            else if (g.sel == DETAIL_CONTROLS)
                game_controls(g.game, SCR_DETAIL);
            else if (g.sel == DETAIL_PICTURE)
                open_picture(g.game);
        }
        break;
    case SCR_PICTURE:
        picture_action(a);
        break;
    case SCR_REMAP:
        remap_action(a);
        break;
    case SCR_LAYOUT:
        layout_action(a);
        break;
    case SCR_HELP:
        if (a == RSL_ACT_UP && g.sel > 0)
            g.sel--;
        if (a == RSL_ACT_DOWN && g.sel < HELP_COUNT - 1)
            g.sel++;
        if (a == RSL_ACT_CONFIRM || a == RSL_ACT_BACK) {
            if (!m.help_seen) {
                m.help_seen = true;
                save_settings();
            }
            go_library();
        }
        break;
    case SCR_TEST:
        if (a == RSL_ACT_BACK)
            go_library();
        break;
    case SCR_DIAG:
        if (a == RSL_ACT_CONFIRM && g.sel == 0) {
            /* Run Python self-test placeholder: the fork added --launch and the
             * forwarder; the self-test is best run from the runtime NRO directly. */
            status(ST_INFO, "Run the runtime NRO from the Homebrew Menu for a self-test.");
        } else if (a == RSL_ACT_BACK) {
            go_library();
        }
        break;
    case SCR_FTP:
        if (g.dialog_open) {   /* "game arrived": left/right, A uses, B sends another */
            if (a == RSL_ACT_LEFT)
                g.dialog_sel = ARRIVED_MORE;
            else if (a == RSL_ACT_RIGHT)
                g.dialog_sel = ARRIVED_LIBRARY;
            else if (a == RSL_ACT_BACK || (a == RSL_ACT_CONFIRM && g.dialog_sel == ARRIVED_MORE))
                g.dialog_open = false;
            else if (a == RSL_ACT_CONFIRM)
                close_ftp(), go_library();
        } else if (a == RSL_ACT_BACK) {
            close_ftp();
            go_library();
        }
        break;
    case SCR_UNPACK:
        if (a == RSL_ACT_BACK)
            cancel_unpack();
        break;
    }
}

/* A tap on the touchscreen: the item is focused, then confirmed (a guide
 * card is only focused); a footer hint does its action. The controller
 * test is left by holding B, which a tap cannot do: its hint leaves at once. */
static void tap(int a, int item)
{
    if (item >= 0) {
        if (g.menu_open)
            g.menu_sel = item;
        else if (g.dialog_open)
            g.dialog_sel = item;
        else
            g.sel = item;
        if (g.screen == SCR_HELP)
            return;
    }
    if (g.screen == SCR_TEST && a == RSL_ACT_BACK)
        go_library();
    else if (a >= 0)
        on_action(a);
}

static void log_event(const rsl_event *e)
{
    static const char *const kind[] = { "down  ", "up    ", "repeat", "EMERGENCY" };
    if (g.evcount == 8) {
        memmove(g.evlog[0], g.evlog[1], sizeof g.evlog[0] * 7);
        g.evcount = 7;
    }
    snprintf(g.evlog[g.evcount++], sizeof g.evlog[0], "%s %s", rsl_ui_tr(kind[e->type]), ui_action_name(e->action));
}

void frame(float dt)
{
    rsl_switch_input_read(&m.pad, &g.raw);

    uint32_t sig = rsl_switch_pad_signature(&m.pad);
    if (sig != m.pad_sig) {
        rsl_log("controller change: style 0x%x -> 0x%x", (unsigned)m.pad_sig, (unsigned)sig);
        m.pad_sig = sig;
        m.reset_pending = true;
        g.pad_connected = padIsConnected(&m.pad);
        g.pad_desc = pad_desc();
    }
    if (m.reset_pending) {
        m.reset_pending = false;
        rsl_input_reset(&g.in, g.raw.buttons);
    }

    rsl_input_update(&g.in, &g.raw, g.now, dt);
    if (g.in.event_count || g.in.pressed_buttons || g.raw.touching)
        m.last_input = g.now;
    if (g.screen == SCR_TEST && g.raw.touching) {
        g.in.cursor_x = g.raw.touch_x / 1280.0f;
        g.in.cursor_y = g.raw.touch_y / 720.0f;
    }
    /* Before the event loop: a capture started by this frame's confirm press
     * must not capture that same press. A completed capture clears this
     * frame's events, so the captured button does not also act as a UI key. */
    if (g.screen == SCR_REMAP)
        remap_capture_tick();

    for (int i = 0; i < g.in.event_count; i++) {
        const rsl_event *e = &g.in.events[i];
        if (g.screen == SCR_TEST)
            log_event(e);
        if (e->type == RSL_EV_EMERGENCY) {
            rsl_log("emergency combo: default controls restored");
            open_remap(GLOBAL_CFG, rsl_ui_tr("Global"), false, SCR_LIBRARY);
            g.edit = g.in.cfg;
            g.edit_dirty = true;
            status(ST_BAD, rsl_ui_tr("Emergency reset: default controls are active. Press + to save them."));
        } else if (e->type != RSL_EV_ACTION_UP && g.capture < 0) {
            on_action(e->action);
        }
    }
    int item, tapped = ui_tap(&item);
    if (g.capture < 0 && (tapped >= 0 || item >= 0))
        tap(tapped, item);
    picture_tick();
    ftp_tick();
    unpack_tick();
}
