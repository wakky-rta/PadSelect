; SPDX-License-Identifier: GPL-2.0-only
; 2026-12-30  PadSelect 0.1.1, additions for the v3.1 Mk.III menu.
; Assemble with ca65/ld65. Bank C1 resident. No DB, DP or X/Y assumptions.
.setcpu "65816"
.segment "CODE"
.org $F500
.export choices, p2slot01, init_mode, allowed, external, both_busy, timeout
CFG_MODE = $FF01A3
PAD2_EN  = $FF02D3
WITNESS  = $FF023F            ; v3.1 wifi_rsvd, zeroed at game load; runtime copy only
TAG      = $FF01B8            ; retired in v2.17, zero in the MCU's cfg_t
CTRL     = $FE1012            ; byte! adjacent $FE1013 is *not* ours
SOURCE   = $FF07E2
PAD2     = $FF07E4
PUBLISHED= $002BF0
AJR      = $F90700
CUR      = $FE1008
SAVE     = $FE1002
LOAD     = $FE1004
SLOT     = $FE100F
SLOTKEY  = $FE1010
OVERLAY  = $FF0710
MENUKEY  = $FF0704
P1       = $C6C7
P2       = $C6B4
STOCK_TIMEOUT = $C681

; Pointer format: word key, 24-bit pointer into the original dispatch tables.
; Odd keys keep mfunc_isenabled_savestate's hook AND test true.
choices:
.word 0
.faraddr $C12628
.word 1
.faraddr $C12614
.word 3
.faraddr $C125EC
.word 5
.faraddr $C12600
.word $FFFF

; Savestate2snes Plus31 v0.5.1 reads C1:F516 in addition to the JSL at C0:B22A.
p2slot01:
.byte "P2SLOT01"
.word $2800, $2100, $2400, $2200
.assert p2slot01 = $F516, error, "client table moved"
.assert * = $F526, error, "client JSL target moved"

; Called instead of the load in ss_init ($C0:B22A). Restore A16 and the full
; word loaded there. Only the per-game SNES mirrors are changed. The source
; cfg_t and the stored setting stay at 5. The marker must be written FIRST.
; The stock PC v7.1 client needs both enable bytes at 1, never mode 3.
.a16
init_mode:
    sep #$20
    .a8
    lda f:CTRL
    cmp #5
    bne init_done
    lda f:CFG_MODE
    cmp #5
    bne init_done
    lda f:PAD2_EN
    cmp #1
    bne init_done
    lda f:TAG
    bne init_done
    lda #$A5
    sta f:TAG
    ; A vanished TAG must not silently turn this game into ordinary ON.
    ; Neither marker is written to the MCU configuration or to disk.
    lda #2
    sta f:WITNESS
    lda #1
    sta f:CFG_MODE
    sta f:CTRL
init_done:
    rep #$20
    .a16
    lda f:CTRL
    rtl

; After the original overlay / NMI_CMD checks, before all three shortcuts.
; Return in A8, Z=1 denies. No changes to CS_INPUT_CUR or history.
.a8
allowed:
    lda f:CTRL
    beq deny
    cmp f:CFG_MODE
    bne deny
    cmp #1
    beq enabled
    cmp #3
    bne deny
    lda f:TAG
    bne deny
    rep #$20
    .a16
    lda f:SOURCE
    bne deny16
    lda f:CUR
    bit #$000B              ; standard pad or NTT, never mouse data
    bne deny16
    bra allow16
.a8
legacy_on:
    lda f:WITNESS
    bne deny                ; normalized 2P with missing TAG
    bra allow               ; ordinary ON, including legacy PC clients
enabled:
    lda f:TAG
    beq legacy_on
    cmp #$A5
    bne deny
    lda f:WITNESS
    cmp #2
    bne deny
    lda f:PAD2_EN
    cmp #1
    bne deny
    lda f:AJR
    and #1                  ; no $4016 manual P1 sample as P2
    beq deny
    rep #$20
    .a16
    lda f:SOURCE
    cmp #1
    bne deny16
    lda f:PAD2
    beq external
    bit #$000B
    bne deny16
    and #$FFF0
    beq deny16
    cmp f:CUR               ; winning physical pad, without keypad ID
    beq allow16
deny16:
    sep #$20
    .a8
deny:
    lda #0
    rtl
.a16
allow16:
    sep #$20
    .a8
allow:
    lda #1
    rtl
.a16
external:
    ; Physical hx_port2 never publishes an empty sample. No physical
    ; remap rules apply here. The fixed clients present one complete
    ; word only after the neutral markers 0001 -> 0000 were observed.
    ; Reject a nonstandard binding before it can reinterpret a pulse.
    lda f:SAVE
    cmp #$1010
    bne deny16
    lda f:LOAD
    cmp #$1020
    bne deny16
    lda f:SLOTKEY
    cmp #$2000
    bne deny16
    lda f:CUR
    cmp #$1010
    beq allow16
    cmp #$1020
    beq allow16
    cmp #$2800
    beq allow16
    cmp #$2100
    beq allow16
    cmp #$2400
    beq allow16
    cmp #$2200
    bne deny16
    bra allow16

; Only reached when both ports are valid and active, P1 lacks L+R.
; The original P1+L+R, idle and mouse cases are not redirected. Preserve
; the legacy P2+L+R decision, and never merge buttons across ports.
.a16
both_busy:
    lda f:PAD2
    and #$0030
    cmp #$0030
    bne :+
    jmp P2
:
    sep #$20
    .a8
    lda f:CTRL
    cmp #1
    beq after_init
    cmp #5
    bne keep8
    lda f:CFG_MODE
    cmp #5
    bne keep8
    bra prefer
after_init:
    lda f:TAG
    cmp #$A5
    bne keep8
prefer:
    lda f:AJR
    and #1
    beq keep8
    lda f:OVERLAY
    beq match2
    rep #$20
    .a16
    lda f:PUBLISHED
    eor #$FFFF
    and f:MENUKEY
    beq keep                ; a remapped P1 menu combo gets priority
match2:
    rep #$20
    .a16
    lda f:SAVE
    beq tryload
    eor #$FFFF
    ora f:PAD2
    inc a
    beq take2
tryload:
    lda f:LOAD
    beq tryslot
    eor #$FFFF
    ora f:PAD2
    inc a
    beq take2
tryslot:
    lda f:SLOT
    and #$007F
    beq keep
    lda f:PAD2
    bit #$0F00
    beq keep
    lda f:SLOTKEY
    beq keep
    eor #$FFFF
    ora f:PAD2
    inc a
    beq take2
.a8
keep8:
    rep #$20
    .a16
keep:
    jmp P1
take2:
    jmp P2

; Original 48-poll bound exhausted: pop the old counter exactly once.
; Never reuse a stale P2 gesture in P2-only mode. Other modes unchanged.
.a16
timeout:
    pla
    lda f:CFG_MODE
    and #$00FF
    cmp #5
    beq keep
    lda f:TAG
    and #$00FF
    cmp #$A5
    beq keep
    jmp STOCK_TIMEOUT

.assert * <= $FC00, error, "bank budget"
