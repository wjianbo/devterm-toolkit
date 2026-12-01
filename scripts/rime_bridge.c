#include <rime_api.h>
#include <stdio.h>
#include <string.h>

static RimeSessionId session;
static char committed[4096];
static char display[8192];

int ime_open(const char *shared, const char *user) {
    RimeTraits traits = {0};
    RIME_STRUCT_INIT(RimeTraits, traits);
    traits.shared_data_dir = shared;
    traits.user_data_dir = user;
    traits.app_name = "rime.devterm_typewriter";
    RimeSetup(&traits);
    RimeInitialize(&traits);
    if (RimeStartMaintenance(True)) RimeJoinMaintenanceThread();
    session = RimeCreateSession();
    if (!session || !RimeSelectSchema(session, "luna_pinyin_simp")) {
        if (session) RimeDestroySession(session);
        RimeFinalize();
        session = 0;
        return 0;
    }
    return 1;
}

int ime_select(const char *schema) {
    RimeClearComposition(session);
    return RimeSelectSchema(session, schema);
}

int ime_key(int key) {
    return RimeProcessKey(session, key, 0);
}

const char *ime_commit(void) {
    RimeCommit commit = {0};
    RIME_STRUCT_INIT(RimeCommit, commit);
    committed[0] = 0;
    if (RimeGetCommit(session, &commit)) {
        snprintf(committed, sizeof committed, "%s", commit.text);
        RimeFreeCommit(&commit);
    }
    return committed;
}

const char *ime_display(void) {
    RimeContext ctx = {0};
    RIME_STRUCT_INIT(RimeContext, ctx);
    display[0] = 0;
    if (RimeGetContext(session, &ctx)) {
        if (ctx.composition.length) {
            snprintf(display, sizeof display, "%s", ctx.composition.preedit);
            for (int i = 0; i < ctx.menu.num_candidates && i < 9; ++i) {
                size_t n = strlen(display);
                snprintf(display + n, sizeof display - n, "  %d.%s", i + 1, ctx.menu.candidates[i].text);
            }
        }
        RimeFreeContext(&ctx);
    }
    return display;
}

void ime_clear(void) { RimeClearComposition(session); }
void ime_close(void) {
    if (session) RimeDestroySession(session);
    session = 0;
    RimeFinalize();
}
