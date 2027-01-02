/* Internal to app/ui: what its files share, grouped below by the file that
 * defines it. ui_controls.c has controller settings; ui_pages.c how to
 * play, the Layout page and Add games over Wi-Fi. */
#ifndef RSL_UI_INTERNAL_H
#define RSL_UI_INTERNAL_H

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

#include "lvgl.h"

#include "loader.h"
#include "log.h"
#include "ui.h"
#include "ui_locale.h"

#ifdef __SWITCH2__
#define S(v) (((v) * 3 + ((v) >= 0 ? 1 : -1)) / 2)
#else
#define S(v) (v)
#endif

#define W S(1280)
#define H S(720)
#define MARGIN S(48)
#define HEADER_H S(76)
#define FOOTER_H S(64)
#define BODY_Y (HEADER_H + S(24))
#define BODY_H (H - FOOTER_H - S(16) - BODY_Y)
#define COVER_W S(220)       /* portrait 2:3 like GOG box art; five per row in the grid */
#define COVER_H S(330)
#define BIG_COVER_W S(320)   /* detail page; 2:3 poster aligned with right card + action bar */
#define BIG_COVER_H S(480)
/* The focus transition and the fade between screens. Keep them short: the
 * console draws every pixel on the CPU (hardware run 28). */
#define FOCUS_FADE_MS 120
#define SCREEN_FADE_MS 150
#define COVER_MAX_PX (600 * 900)  /* larger JPEGs are not decoded: too slow on the CPU */
#define GAP S(21)            /* grid: 5 * 220 + 4 * 21 = 1184, the width between the margins */
#define ROW_GAP S(28)        /* row layout: the focused cover grows 12 % into this */
#define ROW_ROOM S(28)
#define ROW_Y (HEADER_H + S(20))
#define ROOM S(12)           /* space a focused item's outline and scale need */
#define RADIUS S(20)         /* covers: well rounded, like cards in a game store */
#define ICON_PX S(26)        /* height of a button icon next to text */
#define TEST_ICON_PX S(44)   /* controller test */

struct theme_palette {
    const char *key;
    const char *name;
    uint32_t bg;
    uint32_t surface;
    uint32_t surface_hi;
    uint32_t focus_bg;
    uint32_t line;
    uint32_t text;
    uint32_t dim;
    uint32_t accent;
};

extern const struct theme_palette themes[THEME_COUNT];
#define TH         (themes[(g.theme >= 0 && g.theme < THEME_COUNT) ? g.theme : 0])
#define BG         (TH.bg)
#define SURFACE    (TH.surface)
#define SURFACE_HI (TH.surface_hi)
#define FOCUS_BG   (TH.focus_bg)
#define LINE       (TH.line)
#define TEXT       (TH.text)
#define DIM        (TH.dim)
#define ACCENT     g.accent  /* + menu, Accent colour */
#define RED        0xff4b2b
#define AMBER      0xffb547
#define GREEN      0x52d48a
#define ERROR_HUE  10        /* RED's hue: custom accents near it get a warning */

typedef struct {
    int a, b;            /* actions whose live buttons are shown, -1 for none */
    const char *text;
} hint;
#define HINTS(h) h, (int)(sizeof h / sizeof h[0])

/* Objects of the current screen, reset when it is rebuilt. */
struct ui_screen {
    lv_obj_t *scr, *head, *chips, *status_line, *hints;
    const char *note;                    /* footer text while there is no status */
    screen_id screen;
    int layout, theme, info_sel;
    uint32_t accent;
    bool fresh;
    const hint *hint;
    int hint_n;
    uint32_t hint_cfg[RSL_ACT_COUNT];
    lv_obj_t *items[MAX_GAMES];          /* focusable items, indexed like g.sel */
    int count, focused;
    lv_obj_t *menu, *menu_panel, *menu_items[MENU_COUNT], *dialog, *dialog_btn[2];
    lv_obj_t *dialog_title, *dialog_body;
    int dialog_n, dialog_kind_drawn;
    int menu_focused, dialog_focused;
    bool menu_shown, dialog_shown, status_set;
    char status[sizeof g.status];
    status_kind status_kind;
    lv_obj_t *covers[MAX_GAMES], *info;                           /* library */
    lv_obj_t *backdrop;                                           /* picture page: preview canvas */
    lv_obj_t *shade[4], *frame, *shot_text;                       /* picture page */
    unsigned shot_drawn;
    lv_obj_t *values[ROW_COUNT], *capture, *profile, *preset, *unsaved;  /* remap */
    uint32_t row_sig[RSL_ACT_COUNT];
    lv_obj_t *btn[RSL_BTN_NAV_UP], *act[RSL_ACT_COUNT], *dot[2], *stick_val[2], *events, *pad;
    int dot_x[2], dot_y[2];
    lv_obj_t *mem_bar, *mem_text, *log[RSL_LOG_KEEP];             /* diagnostics */
    lv_obj_t *theme_swatch[THEME_COUNT];                         /* layout */
    int theme_drawn;
    lv_obj_t *ftp_state, *ftp_game, *ftp_bar, *ftp_progress, *ftp_file, *ftp_count;   /* add games over Wi-Fi */
    lv_obj_t *ftp_note, *ftp_help, *arrived_title;                /* "<title> arrived"; what to do */
    bool ftp_note_shown;
    char ftp_id[64];                                              /* the game being received */
    uint64_t ftp_rate_bytes;
    uint32_t ftp_rate_at;
    double ftp_rate;
    uint64_t ftp_from;                                            /* g.ftp.expect_from it belongs to */
    lv_obj_t *unpack_stage, *unpack_bar, *unpack_progress, *unpack_file, *unpack_count;
    uint64_t unpack_rate_bytes;
    uint32_t unpack_rate_at;
    double unpack_rate;
};

/* ui.c: the screen frame, building and updating screens */
extern struct ui_screen u;
extern const char *const action_label[RSL_ACT_COUNT];
extern const char *const preset_label[RSL_PRESET_COUNT];
extern const char *const layout_name[LAYOUT_COUNT];
lv_obj_t *screen(const char *title, const hint *h, int n);

/* ui_style.c: fonts, shared styles, the accent */
extern const lv_font_t *f_s, *f_grid, *f_m, *f_l, *f_xl, *f_hero;
extern const lv_font_t *f_icon, *f_icon_big;    /* the console's button icons; NULL on the host */
extern char icon[RSL_BTN_NAV_UP][4];              /* UTF-8 of each button's icon, "" if none */
extern char stick_icon[2][4];                     /* the left and right stick's */
extern lv_style_t st_screen, st_card, st_pill, st_focusable, st_focus, st_grow, st_grow_row, st_row,
                  st_focus_fill, st_button, st_chip, st_title_focus, st_toggle, st_toggle_on, st_icon_on;
void style_set_fallback_font(const void *ttf, size_t len);
void style_init(const void *ttf, size_t ttf_len, const void *icons, size_t icons_len);
void set_theme(void);
void set_accent(void);

/* ui_widgets.c: building blocks, touch */
lv_obj_t *box(lv_obj_t *parent);
lv_obj_t *flex(lv_obj_t *parent, lv_flex_flow_t flow, int gap);
lv_obj_t *label(lv_obj_t *parent, const lv_font_t *font, uint32_t color, const char *text);
lv_obj_t *para(lv_obj_t *parent, const lv_font_t *font, uint32_t color, const char *text);
lv_obj_t *shape(lv_obj_t *parent, int x, int y, int w, int h, uint32_t color, lv_opa_t opa, int radius);
void set_text(lv_obj_t *l, const char *s);
void set_textf(lv_obj_t *l, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
lv_obj_t *meter(lv_obj_t *parent, int w);
lv_obj_t *pill(lv_obj_t *parent, uint32_t color, const char *text);
void focusable(lv_obj_t *o, lv_style_t *grow);
void focus_text(lv_obj_t *row, lv_obj_t *text);
lv_obj_t *button(lv_obj_t *parent, const char *text, int width);
lv_obj_t *card(lv_obj_t *parent, const char *title, int x, int y, int w, int h);
lv_obj_t *fact(lv_obj_t *parent, const char *key);
lv_obj_t *note(lv_obj_t *parent, uint32_t color, const char *text);
void heading(lv_obj_t *list, const char *text, int above);
void scrolls(lv_obj_t *o, lv_dir_t dir);
lv_obj_t *scroller(lv_obj_t *parent, int y);
lv_obj_t *overlay(lv_obj_t *parent);
lv_obj_t *dialog_card(lv_obj_t *s);
const char *glyph(const rsl_input_config *c, int b);
int key(int a);
lv_obj_t *button_chip(lv_obj_t *parent, const rsl_input_config *c, int b);
void hints(lv_obj_t *row, const hint *h, int n);
void make_room(lv_obj_t *o);
void tappable_item(lv_obj_t *o, int i);

/* ui_art.c: covers */
extern lv_draw_buf_t *thumb[MAX_GAMES];           /* grid covers, NULL until decoded or without one */
const char *title_of(int i);
uint32_t tint(int i);
void paint(lv_draw_buf_t *dst, const void *src, int32_t scale, const lv_area_t *a);
lv_obj_t *cover(lv_obj_t *parent, int i, int w, int h, lv_draw_buf_t *buf);
lv_draw_buf_t *detail_cover(int i);
void load_next_thumb(void);
void art_init(void);

/* ui_library.c: the library layouts, the + menu */
void side_menu(lv_obj_t *s, const char *title, const char *const (*text)[2], int n, int dyn,
               const char *dyn_sub);
void status_pill(lv_obj_t *parent, const struct game_info *gi);
void row_info(void);
void build_library(lv_obj_t *s);

/* ui_detail.c */
void build_detail(lv_obj_t *s);
void update_detail(void);

/* ui_picture.c */
void build_picture(lv_obj_t *s);
void update_picture(void);

/* ui_controls.c */
void build_remap(lv_obj_t *s);
void update_remap(void);
void build_test(lv_obj_t *s);
void update_test(void);
void build_diag(lv_obj_t *s);
void update_diag(void);

/* ui_pages.c */
void build_help(lv_obj_t *s);
void build_layout(lv_obj_t *s);
void update_layout(void);
void build_ftp(lv_obj_t *s);
void update_ftp(void);
void build_unpack(lv_obj_t *s);
void update_unpack(void);

#endif
