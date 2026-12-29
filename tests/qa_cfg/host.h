/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef TEST_HOST_H
#define TEST_HOST_H
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <stdbool.h>
#define CONFIG_MK3 1
#define IN_AHBRAM
#define SRM_SLOT_COUNT 4
extern char file_path[];
#define SAVE_BASEDIR "/sd2snes/saves/"
#define SRAM_MENU_CFG_ADDR 0xFF0100L
#define SRAM_CFG_PLAYER_REPEAT_ADDR 0xFF02D9L
#define SRAM_CHEAT_FLAGS_ADDR 0xFF0500L
#define SRAM_LASTGAME_DIR_ADDR 0xFF1F00L
#define SRAM_LASTGAME_FILE_ADDR 0xFF4A00L
#define SRAM_FAVORITEGAMES_ADDR 0xFF6000L
#define SRAM_GAMEINFO_ADDR 0xFF7400L
#define SRAM_GAMEOPT_ADDR 0xFF4900L
#define FEAT_2100 (1 << 6)
#define FEAT_2100_LIMIT(x) (((x)&15) << 7)
#define FEAT_CC92 (1 << 14)
#define FEAT_PF94 (1 << 15)
typedef struct { unsigned has_cx4,has_gsu,has_msu1,fpga_features; } snes_romprops_t;
typedef char TCHAR;
typedef unsigned UINT;
typedef FILE *FIL;
#define FILE_OK 0
#define FILE_ERR 1
#define FR_OK 0
#define FR_NO_FILE 4
#define FR_NO_PATH 5
#define FA_READ 1
#define FA_WRITE 2
#define FA_CREATE_ALWAYS 8
extern FIL file_handle;
extern int file_res, file_status;
void file_open(const uint8_t *path, int mode);
void file_close(void);
#define f_gets(buf,sz,fp) fgets((buf),(sz),*(fp))
#define f_tell(fp) ftell(*(fp))
#define f_lseek(fp,n) fseek(*(fp),(n),SEEK_SET)
#define f_eof(fp) feof(*(fp))
#define f_error(fp) ferror(*(fp))
#define f_puts(str,fp) fputs((str),*(fp))
#define f_putc(c,fp) fputc((c),*(fp))
int f_printf(FIL *, const char *, ...);
#define f_read(fp,buf,n,nb) (*(nb)=fread((buf),1,(n),*(fp)))
int f_unlink(const char *);
int path_asset(char *,unsigned,const char *,const char *,const char *);
void path_asset_mkdir(const char *);
int path_is_gb(const char *);
void sram_writeblock(const void *,uint32_t,size_t);
void sram_readblock(void *,uint32_t,size_t);
uint64_t srtctime2bcdtime(uint8_t *);
void bcdtime2srtctime(uint64_t,uint8_t *);
/* Dead code references in upstream UI / game identification helpers. */
int f_open(FIL *,const char *,int);
int f_close(FIL *);
int f_stat(const char *,void *);
int f_rename(const char *,const char *);
void sram_writebyte(uint8_t,uint32_t);
void sram_writestrn(uint8_t *,uint32_t,unsigned);
void smc_set_file_span(int);
void smc_id(snes_romprops_t *,int);
void fpga_set_features(unsigned);
void fpga_set_dac_boost(unsigned);
extern unsigned current_features;
#endif
