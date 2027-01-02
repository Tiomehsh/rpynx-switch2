/* Game details: poster on the left, structured info card and full-width
 * action bar on the right, aligned top-to-bottom like a console store page. */
#include <dirent.h>
#include <sys/stat.h>
#include <time.h>

#include "ui_internal.h"

static const hint dialog_hints[] = { { RSL_ACT_CONFIRM, -1, "OK" }, { RSL_ACT_BACK, -1, "Back" } };

static const hint detail_scroll_hints[] = {
    { RSL_ACT_HIDE_UI, -1, "Delete game" }, { RSL_ACT_UP, RSL_ACT_DOWN, "Scroll" },
    { RSL_ACT_CONFIRM, -1, "Select" }, { RSL_ACT_BACK, -1, "Back" },
};

static void sync_detail_dialog(int kind)
{
    int i = g.game;
    char text[512];
    if (kind == DLG_DELETE && i >= 0 && i < g.game_count) {
        const struct game_info *gi = &g.info[i];
        set_text(u.dialog_title, rsl_ui_tr("Delete game"));
        if (gi->is_zip) {
            snprintf(text, sizeof text, rsl_ui_tr("Delete archive \"%s\"?\n\nThis will remove games/%s (%.1f MB) from the SD card."),
                     title_of(i), g.games[i], (double)gi->zip_size / 1e6);
        } else {
            snprintf(text, sizeof text, rsl_ui_tr("Delete \"%s\"?\n\nThis will remove the games/%s folder and its assets from the SD card. Your saves (saves/) will be kept."),
                     title_of(i), g.games[i]);
        }
        lv_label_set_text(u.dialog_body, text);
        set_text(u.dialog_btn[DEL_CANCEL], "Cancel");
        lv_obj_set_width(u.dialog_btn[DEL_CANCEL], S(180));
        lv_obj_set_hidden(u.dialog_btn[DEL_CANCEL], false);
        set_text(u.dialog_btn[DEL_CONFIRM], "Delete");
        lv_obj_set_width(u.dialog_btn[DEL_CONFIRM], S(200));
        lv_obj_set_style_text_color(u.dialog_btn[DEL_CONFIRM], lv_color_hex(RED), 0);
        lv_obj_set_style_text_color(u.dialog_btn[DEL_CONFIRM], lv_color_hex(TEXT), LV_STATE_FOCUSED);
        u.dialog_n = DEL_COUNT;
    } else {
        set_text(u.dialog_title, rsl_ui_tr("Games need full memory"));
        snprintf(text, sizeof text, rsl_ui_tr("The loader was opened from the Album, as an applet with only %llu MiB of memory. Ren'Py games crash the whole console in this mode, so they do not start here.\n\nTo "
                 "play: close the loader, then hold R while opening any game from the HOME menu. The loader then starts with full memory."),
                 (unsigned long long)(g.mem_total >> 20));
        lv_label_set_text(u.dialog_body, text);
        lv_obj_set_hidden(u.dialog_btn[DEL_CANCEL], true);
        set_text(u.dialog_btn[0], "OK");
        lv_obj_set_width(u.dialog_btn[0], S(240));
        lv_obj_set_style_text_color(u.dialog_btn[0], lv_color_hex(TEXT), 0);
        lv_obj_remove_local_style_prop(u.dialog_btn[0], LV_STYLE_TEXT_COLOR, LV_STATE_FOCUSED);
        u.dialog_n = 1;
    }
    u.dialog_focused = -1;
    u.dialog_kind_drawn = kind;
}

/* Applet-mode notice and delete-game confirmation share the modal dialog on the detail page. */
static void build_dialog(lv_obj_t *s)
{
    lv_obj_t *c = dialog_card(s);
    u.dialog_title = label(c, f_l, RED, "");
    u.dialog_body = para(c, f_m, TEXT, "");
    lv_obj_t *row = flex(c, LV_FLEX_FLOW_ROW, S(20));
    make_room(row);
    u.dialog_btn[DEL_CANCEL] = button(row, rsl_ui_tr("Cancel"), S(180));
    u.dialog_btn[DEL_CONFIRM] = button(row, rsl_ui_tr("OK"), S(240));
    hints(flex(c, LV_FLEX_FLOW_ROW, S(28)), HINTS(dialog_hints));
    sync_detail_dialog(g.dialog_open ? g.dialog_kind : DLG_APPLET);
}

/* A play triangle filling the object, in its (inherited) text colour: the
 * console's text font has no ▶. */
static void draw_play(lv_event_t *e)
{
    lv_obj_t *o = lv_event_get_target_obj(e);
    lv_draw_triangle_dsc_t d;
    lv_area_t a;
    lv_obj_get_coords(o, &a);
    lv_draw_triangle_dsc_init(&d);
    d.color = lv_obj_get_style_text_color(o, 0);
    d.p[0].x = d.p[2].x = a.x1;
    d.p[0].y = a.y1;
    d.p[1].x = a.x2;
    d.p[1].y = (a.y1 + a.y2) / 2;
    d.p[2].y = a.y2;
    lv_draw_triangle(lv_event_get_layer(e), &d);
}

/* Primary hero CTA button with a play triangle and subtle accent fill. */
static lv_obj_t *play_button(lv_obj_t *parent, const char *text, int width, bool enabled)
{
    lv_obj_t *b = flex(parent, LV_FLEX_FLOW_ROW, S(14));
    lv_obj_set_flex_align(b, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
    lv_obj_set_style_text_color(b, lv_color_hex(enabled ? TEXT : DIM), 0);
    lv_obj_add_style(b, &st_button, 0);
    if (enabled) {
        lv_obj_set_style_bg_color(b, lv_color_mix(lv_color_hex(ACCENT), lv_color_hex(FOCUS_BG), LV_OPA_30), 0);
        lv_obj_set_style_border_color(b, lv_color_mix(lv_color_hex(ACCENT), lv_color_hex(LINE), LV_OPA_70), 0);
    }
    focusable(b, NULL);
    lv_obj_add_style(b, &st_focus_fill, LV_STATE_FOCUSED);
    lv_obj_set_width(b, width);
    lv_obj_t *ic = box(b);
    lv_obj_set_size(ic, S(16), S(18));
    lv_obj_add_event_cb(ic, draw_play, LV_EVENT_DRAW_MAIN, NULL);
    lv_label_set_text(lv_label_create(b), rsl_ui_tr(text));
    return b;
}

static bool ends_with_ci(const char *s, const char *suf)
{
    size_t sl = strlen(s), fl = strlen(suf);
    if (sl < fl)
        return false;
    s += sl - fl;
    for (size_t k = 0; k < fl; k++) {
        char a = s[k], b = suf[k];
        if (a >= 'A' && a <= 'Z') a += 'a' - 'A';
        if (b >= 'A' && b <= 'Z') b += 'a' - 'A';
        if (a != b) return false;
    }
    return true;
}

static void format_save_summary(const char *game_id, char *out, size_t len)
{
    char dirp[320], fp[600];
    snprintf(dirp, sizeof dirp, ROOT "/saves/%.127s", game_id);
    DIR *d = opendir(dirp);
    int saves = 0;
    bool has_persistent = false;
    time_t latest = 0;
    if (d) {
        struct dirent *de;
        while ((de = readdir(d)) != NULL) {
            if (de->d_name[0] == '.')
                continue;
            bool is_save = ends_with_ci(de->d_name, ".save");
            bool is_pers = strcmp(de->d_name, "persistent") == 0;
            if (!is_save && !is_pers)
                continue;
            if (is_save)
                saves++;
            else
                has_persistent = true;
            snprintf(fp, sizeof fp, "%s/%s", dirp, de->d_name);
            struct stat st;
            if (stat(fp, &st) == 0 && st.st_mtime > latest)
                latest = st.st_mtime;
        }
        closedir(d);
    }

    char date[24] = "";
    if (latest > 0) {
        struct tm tm_buf;
        if (localtime_r(&latest, &tm_buf))
            strftime(date, sizeof date, "%Y-%m-%d", &tm_buf);
    }
    if (saves > 0 && date[0])
        snprintf(out, len, rsl_ui_tr("%d saves · %s"), saves, date);
    else if (saves > 0)
        snprintf(out, len, rsl_ui_tr("%d saves"), saves);
    else if (has_persistent && date[0])
        snprintf(out, len, rsl_ui_tr("Played · %s"), date);
    else
        snprintf(out, len, "%s", rsl_ui_tr("No saves yet"));
}

static bool has_game_controls(const char *game_id)
{
    char path[320];
    struct stat st;
    snprintf(path, sizeof path, CTRL_DIR "/games/%.127s.json", game_id);
    return stat(path, &st) == 0 && S_ISREG(st.st_mode);
}

static lv_obj_t *stat_cell(lv_obj_t *row, const char *k)
{
    lv_obj_t *cell = flex(row, LV_FLEX_FLOW_COLUMN, S(6));
    lv_obj_set_flex_grow(cell, 1);
    label(cell, f_s, DIM, rsl_ui_tr(k));
    lv_obj_t *val = flex(cell, LV_FLEX_FLOW_ROW, S(10));
    lv_obj_set_flex_align(val, LV_FLEX_ALIGN_START, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
    lv_obj_set_width(val, lv_pct(100));
    return val;
}

/* Up and down on the detail page: the facts can run longer than the room
 * above the buttons. */
void ui_scroll(int dir)
{
    if (u.screen == SCR_DETAIL && u.info)
        lv_obj_scroll_by_bounded(u.info, 0, -dir * S(160), LV_ANIM_ON);
}

void build_detail(lv_obj_t *s)
{
    int i = g.game;
    const struct game_info *gi = &g.info[i];
    const char *problem = !g.game_ok[i] ? rsl_ui_tr("this folder has no game/ folder inside. Copy the whole "
                                          "exported game folder.") : gi->problem;
    bool can_launch = gi->is_zip || !problem[0];
    char buf[300];

    int top_y = BODY_Y + S(12);
    int bot_y = top_y + BIG_COVER_H;

    lv_obj_t *c = cover(s, i, BIG_COVER_W, BIG_COVER_H, detail_cover(i));
    lv_obj_set_style_clip_corner(c, true, 0);
    lv_obj_set_style_border_color(c, lv_color_hex(LINE), 0);
    lv_obj_set_style_border_width(c, S(1), 0);
    lv_obj_set_pos(c, MARGIN, top_y);

    int x = MARGIN + BIG_COVER_W + S(44);
    int col_w = W - MARGIN - x;

    /* Full-width action bar aligned with the cover's bottom edge and card width:
     * [ ▶ Launch game ]  [ Controller settings ]  [ Change picture ] */
    int gap = S(16);
    int w_sec = (col_w - gap * 2 - S(340)) / 2;
    int w_pri = col_w - gap * 2 - w_sec * 2;
    lv_obj_t *row = flex(s, LV_FLEX_FLOW_ROW, gap);
    make_room(row);
    u.items[DETAIL_LAUNCH] = play_button(row, gi->is_zip ? "Unpack" :
                                         problem[0] ? "Can't launch" : "Launch game", w_pri, can_launch);
    u.items[DETAIL_CONTROLS] = button(row, rsl_ui_tr("Controller settings"), w_sec);
    u.items[DETAIL_PICTURE] = button(row, rsl_ui_tr("Change picture"), w_sec);
    if (!can_launch) {
        lv_obj_set_style_text_color(u.items[DETAIL_LAUNCH], lv_color_hex(DIM), 0);
        lv_obj_set_style_text_color(u.items[DETAIL_LAUNCH], lv_color_hex(DIM), LV_STATE_FOCUSED);
    }
    if (gi->is_zip) {
        for (int k = DETAIL_CONTROLS; k < DETAIL_COUNT; k++) {
            lv_obj_set_style_text_color(u.items[k], lv_color_hex(DIM), 0);
            lv_obj_set_style_text_color(u.items[k], lv_color_hex(DIM), LV_STATE_FOCUSED);
        }
    }
    u.count = DETAIL_COUNT;
    lv_obj_update_layout(row);
    int row_h = lv_obj_get_height(row);
    lv_obj_set_pos(row, x - ROOM, bot_y - row_h + ROOM);

    /* Right column above the action bar: Title + Badges + Structured 2x2 Info Card. */
    int info_h = (bot_y - row_h - S(16)) - (top_y - S(4));
    lv_obj_t *col = u.info = flex(s, LV_FLEX_FLOW_COLUMN, S(16));
    scrolls(col, LV_DIR_VER);
    lv_obj_set_pos(col, x, top_y - S(4));
    lv_obj_set_size(col, col_w, info_h);

    /* Title + inline status & folder path */
    lv_obj_t *hdr = flex(col, LV_FLEX_FLOW_COLUMN, S(10));
    lv_obj_set_width(hdr, lv_pct(100));
    para(hdr, f_xl, TEXT, title_of(i));
    lv_obj_t *sub = flex(hdr, LV_FLEX_FLOW_ROW_WRAP, S(12));
    lv_obj_set_width(sub, lv_pct(100));
    lv_obj_set_flex_align(sub, LV_FLEX_ALIGN_START, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
    status_pill(sub, gi);
    snprintf(buf, sizeof buf, "games/%s", g.games[i]);
    label(sub, f_s, DIM, buf);

    /* 2x2 structured info card (st_card) */
    lv_obj_t *info_card = flex(col, LV_FLEX_FLOW_COLUMN, S(18));
    lv_obj_add_style(info_card, &st_card, 0);
    lv_obj_set_width(info_card, lv_pct(100));
    lv_obj_set_style_pad_hor(info_card, S(24), 0);
    lv_obj_set_style_pad_ver(info_card, S(20), 0);

    /* Row 1: Engine / Size  |  Runtime */
    lv_obj_t *r1 = flex(info_card, LV_FLEX_FLOW_ROW, S(24));
    lv_obj_set_width(r1, lv_pct(100));
    if (gi->is_zip) {
        lv_obj_t *v1 = stat_cell(r1, "Size");
        snprintf(buf, sizeof buf, "%.1f MB", (double)gi->zip_size / 1e6);
        label(v1, f_m, TEXT, buf);
    } else {
        lv_obj_t *v1 = stat_cell(r1, "Engine");
        snprintf(buf, sizeof buf, "Ren'Py %s", gi->renpy[0] ? gi->renpy : rsl_ui_tr("unknown"));
        lv_obj_t *el = label(v1, f_m, TEXT, buf);
        lv_obj_set_flex_grow(el, 1);
        lv_label_set_long_mode(el, LV_LABEL_LONG_MODE_DOTS);
    }
    lv_obj_t *v2 = stat_cell(r1, "Runtime");
    label(v2, f_m, TEXT, gi->runtime[0] ? gi->runtime : rsl_ui_tr("none"));
    if (gi->runtime[0])
        pill(v2, gi->runtime_ok ? GREEN : RED, gi->runtime_ok ? rsl_ui_tr("installed") : rsl_ui_tr("missing"));

    /* Hairline divider inside card */
    shape(info_card, 0, 0, lv_pct(100), 1, LINE, LV_OPA_COVER, 0);

    /* Row 2: Saves  |  Controller profile */
    lv_obj_t *r2 = flex(info_card, LV_FLEX_FLOW_ROW, S(24));
    lv_obj_set_width(r2, lv_pct(100));
    lv_obj_t *v3 = stat_cell(r2, "Saves");
    format_save_summary(g.games[i], buf, sizeof buf);
    label(v3, f_m, TEXT, buf);

    lv_obj_t *v4 = stat_cell(r2, "Controls");
    bool per_game = !gi->is_zip && has_game_controls(g.games[i]);
    if (per_game)
        pill(v4, ACCENT, rsl_ui_tr("Per-game"));
    else
        label(v4, f_m, TEXT, rsl_ui_tr("Global default"));

    /* Optional notes / issues below the card */
    if (gi->is_zip) {
        note(col, AMBER, rsl_ui_tr("Select Unpack to extract game files, pack non-ASCII assets, and detect Ren'Py 7/8 runtime. The .zip is removed on success."));
    }
    if (gi->recompile)
        note(col, AMBER, rsl_ui_tr("Ren'Py 7 game, recompiled from its .rpy sources for Ren'Py 8. Experimental."));
    if (!gi->is_zip && problem[0]) {
        snprintf(buf, sizeof buf, rsl_ui_tr("Can't start: %s"), problem);
        note(col, RED, buf);
    }
    if (gi->issues) {
        snprintf(buf, sizeof buf, gi->issues == 1 ? rsl_ui_tr("%d performance issues found by the importer:") :
                 rsl_ui_tr("%d performance issues found by the importer:"), gi->issues);
        lv_obj_t *n = note(col, AMBER, buf);
        for (int k = 0; k < gi->issues && k < 3; k++) {
            snprintf(buf, sizeof buf, "-  %s", gi->issue[k]);
            para(n, f_s, DIM, buf);
        }
        if (gi->issues > 3)
            label(n, f_s, DIM, rsl_ui_tr("-  ... see the importer's report"));
    }
    lv_obj_update_layout(col);
    if (lv_obj_get_scroll_bottom(col) > 0) {
        u.hint = detail_scroll_hints;
        u.hint_n = (int)(sizeof detail_scroll_hints / sizeof detail_scroll_hints[0]);
        hints(u.hints, u.hint, u.hint_n);
    }
    build_dialog(s);
}

void update_detail(void)
{
    if (g.dialog_open && u.dialog_kind_drawn != g.dialog_kind)
        sync_detail_dialog(g.dialog_kind);
}
