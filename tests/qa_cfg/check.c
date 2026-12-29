/* SPDX-License-Identifier: GPL-2.0-only
 * Host regression for the unmodified ludufre/sd2snes v3.1 firmware sources.
 * Simulate card I/O and the two shared-memory regions. No ROM or SD access.
 */
#include "host.h"
#include "cfg.h"
#include "gameopt.h"
#include <stdarg.h>

extern cfg_t CFG;
FIL file_handle;
int file_status, file_res;
snes_romprops_t romprops;
char current_filename[] = "game.sfc";
unsigned current_features;
static uint8_t cfg_buf[sizeof(cfg_t)], go_buf[GAMEOPT_BLK_SIZE];
static const char *local(const char *path) {
    if (!strcmp(path, CFG_FILE)) return "test-global.yml";
    if (!strcmp(path, SAVE_BASEDIR "game.yml")) return "test-local.yml";
    if (!strcmp(path, SAVE_BASEDIR "game.slot")) return "test-local.slot";
    abort();
}
void file_open(const uint8_t *path, int mode) {
    assert(!file_handle);
    assert(mode == FA_READ || mode == (FA_WRITE|FA_CREATE_ALWAYS));
    file_handle = fopen(local((const char *)path), mode == FA_READ ? "rb" : "wb");
    file_res = file_handle ? FR_OK : FR_NO_FILE;
    file_status = file_handle ? FILE_OK : FILE_ERR;
}
void file_close(void) {
    if (file_handle) {
        assert(!ferror(file_handle));
        assert(!fclose(file_handle));
        file_handle = NULL;
    }
}
int f_printf(FIL *fp, const char *fmt, ...) {
    va_list args;
    va_start(args, fmt);
    int n;
    /* FatFs uses 32-bit long; promote the 32-bit BCD chunks on LP64 hosts. */
    if (!strcmp(fmt, "%s: %06lX%08lX\n")) {
        const char *key = va_arg(args, const char *);
        unsigned long hi = va_arg(args, uint32_t);
        unsigned long lo = va_arg(args, uint32_t);
        n = fprintf(*fp, fmt, key, hi, lo);
    } else n = vfprintf(*fp, fmt, args);
    va_end(args);
    assert(n > 0);
    return n;
}
int f_unlink(const char *path) {return remove(local(path));}
int path_asset(char *buf, unsigned n, const char *base, const char *src, const char *ext) {
    assert(!strcmp(base,SAVE_BASEDIR) && !strcmp(src,current_filename));
    return snprintf(buf,n,"%sgame%s",base,ext);
}
void path_asset_mkdir(const char *path) {(void)local(path);}
int path_is_gb(const char *name) {assert(!strcmp(name,current_filename));return 0;}
void sram_writeblock(const void *src, uint32_t addr, size_t n) {
    if (addr == SRAM_MENU_CFG_ADDR && n == sizeof cfg_buf) memcpy(cfg_buf,src,n);
    else if (addr == SRAM_GAMEOPT_ADDR && n == sizeof go_buf) memcpy(go_buf,src,n);
    else abort();
}
void sram_readblock(void *dst, uint32_t addr, size_t n) {
    assert(addr == SRAM_MENU_CFG_ADDR && n == sizeof cfg_buf);
    memcpy(dst,cfg_buf,n);
}
/* Time conversion is unrelated to the settings under test. */
uint64_t srtctime2bcdtime(uint8_t *t) {(void)t;return 0x20261201000000ULL;}
void bcdtime2srtctime(uint64_t v, uint8_t *t) {(void)v;(void)t;}
void fpga_set_features(unsigned f) {(void)f;abort();}
void fpga_set_dac_boost(unsigned f) {(void)f;abort();}

enum { P2_IDX=8, MODE_IDX=14, DEFER=GAMEOPT_V_DEFAULT };
static void expect(int mode, int p2) {
    assert(CFG.enable_ingame_savestate == mode);
    assert(CFG.enable_ingame_pad2 == p2);
    assert(CFG.enable_ingame_hook && CFG.enable_ingame_buttons);
    assert(CFG.enable_savestate_slots && CFG.enable_cheat_overlay);
    assert(CFG.ingame_buttons_savestate == 0x1010);
    assert(CFG.ingame_buttons_loadstate == 0x1020);
    assert(CFG.ingame_buttons_changestate == 0x2000);
    assert(CFG.ingame_buttons_menu == 0x4230);
    cfg_load_to_menu();
    assert(cfg_buf[0xA3] == mode && cfg_buf[0x1D3] == p2 && cfg_buf[0xB8] == 0 && cfg_buf[0x13F] == 0);
}
static void set_option(unsigned i, int v) {
    gameopt_command(current_filename, GAMEOPT_OP_SET, i, v, 0);
    assert(go_buf[GAMEOPT_H_RESULT] == GAMEOPT_RES_OK);
    assert(go_buf[GAMEOPT_VAL+i] == v);
}
static void check_key(const char *name, const char *key, int v, int boolean) {
    FILE *f=fopen(name,"rb");
    assert(f);
    char line[512], target[128];
    int found=0;
    if (boolean) snprintf(target,sizeof target,"%s: %s\n",key,v?"true":"false");
    else snprintf(target,sizeof target,"%s: %d\n",key,v);
    while (fgets(line,sizeof line,f)) {
        if (!strncmp(line,key,strlen(key)) && line[strlen(key)]==':') {
            assert(!strcmp(line,target));
            found++;
        }
    }
    assert(!ferror(f) && !fclose(f));
    assert(found == (v != DEFER));
}
static void read_global(int global, int pad) {
    memset(&CFG,0xA5,sizeof CFG);
    assert(cfg_load()==0);
    expect(global,pad);
    check_key("test-global.yml","EnableIngameSavestate",global,0);
    check_key("test-global.yml","EnableIngamePad2",pad,1);
}
static void roundtrip(int global,int pad,int override,int pad_override) {
    cfg_defaults(&CFG);
    cfg_load_to_menu();
    cfg_buf[0xA3] = global;
    cfg_buf[0x1D3] = pad;
    cfg_get_from_menu();
    assert(cfg_save()==0);
    read_global(global,pad);
    FILE *f=fopen("test-local.yml","wb");
    assert(f);
    fputs("---\nExtraSetting: 17\nSaveStateSlot: 4\n",f);
    assert(!fclose(f));
    set_option(MODE_IDX,override);
    set_option(P2_IDX,pad_override);
    check_key("test-local.yml","EnableIngameSavestate",override,0);
    check_key("test-local.yml","EnableIngamePad2",pad_override,1);
    int effective=override == DEFER ? global : override;
    int effective_pad=pad_override == DEFER ? pad : pad_override;
    for (int pass=0;pass<2;pass++) {
        gameopt_apply(current_filename);
        expect(effective,effective_pad);
        gameopt_stage(GAMEOPT_RES_OK);
        assert(go_buf[GAMEOPT_VAL+MODE_IDX]==override);
        assert(go_buf[GAMEOPT_VAL+P2_IDX]==pad_override);
        assert(go_buf[GAMEOPT_GLOBAL+MODE_IDX]==global);
        assert(go_buf[GAMEOPT_GLOBAL+P2_IDX]==pad);
        assert(go_buf[GAMEOPT_OFF+2*MODE_IDX]==0xA3 && !go_buf[GAMEOPT_OFF+2*MODE_IDX+1]);
        /* Menu-only options must be refused in the running game's overlay. */
        gameopt_command(current_filename,GAMEOPT_OP_SET,MODE_IDX,0,1);
        assert(go_buf[GAMEOPT_H_RESULT]==GAMEOPT_RES_FAIL);
        /* Only a simulated PSRAM mirror change, no hardware / NMI under test. */
        if (effective==5 && effective_pad) {
            cfg_buf[0xA3]=1;
            cfg_buf[0xB8]=0xA5;
            cfg_buf[0x13F]=2;
        }
        assert(cfg_save()==0);
        assert(CFG.enable_ingame_savestate==effective);
        gameopt_restore();
        expect(global,pad);
        read_global(global,pad);
    }
    check_key("test-local.yml","ExtraSetting",17,0);
    check_key("test-local.yml","SaveStateSlot",4,0);
    /* Explicitly restore inheritance and confirm only the unrelated keys remain. */
    set_option(MODE_IDX,DEFER);
    set_option(P2_IDX,DEFER);
    gameopt_apply(current_filename);
    expect(global,pad);
    gameopt_restore();
    check_key("test-local.yml","EnableIngameSavestate",DEFER,0);
    check_key("test-local.yml","EnableIngamePad2",DEFER,1);
    check_key("test-local.yml","ExtraSetting",17,0);
    check_key("test-local.yml","SaveStateSlot",4,0);
}
static void old_settings(void) {
    /* Legacy 0/1 and boolean forms, with explicit -1 inheritance. */
    const char *forms[]={"0","1","false","true"};
    for (int i=0;i<4;i++) {
        FILE *f=fopen("test-global.yml","wb");
        assert(f);
        fprintf(f,"---\nEnableIngameSavestate: %s\nEnableIngamePad2: true\n",forms[i]);
        assert(!fclose(f));
        f=fopen("test-local.yml","wb");
        assert(f);
        fputs("---\nEnableIngameSavestate: -1\nEnableIngamePad2: false\n",f);
        assert(!fclose(f));
        assert(!cfg_load());
        expect(i&1,1);
        gameopt_apply(current_filename);
        expect(i&1,0);
        gameopt_restore();
        expect(i&1,1);
        assert(!cfg_save());
        read_global(i&1,1);
    }
}
int main(void) {
    old_settings();
    int modes[]={0,1,3,5,DEFER}, p2[]={0,1,DEFER}, count=0;
    for (int i=0;i<4;i++) for(int j=0;j<2;j++)
        for (int k=0;k<5;k++) for(int m=0;m<3;m++) {
            roundtrip(modes[i],p2[j],modes[k],p2[m]);
            count++;
        }
    assert(count==120);
    fprintf(stderr,"PASS: 4 legacy inputs plus %d global/per-game mode and pad2 cases, 2 loads each, defaults restored.\n",count);
    return 0;
}
