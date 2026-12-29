#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
set -eu
cd "$(dirname "$0")"
CXX=${CXX:-x86_64-w64-mingw32-g++-win32}
WINDRES=${WINDRES:-x86_64-w64-mingw32-windres}
"$WINDRES" --preprocessor="$CXX" --preprocessor-arg=-E --preprocessor-arg=-xc --preprocessor-arg=-DRC_INVOKED -i app.rc -O coff -o app.res.o
"$CXX" -std=c++17 -DUNICODE -D_UNICODE -Wall -Wextra -Werror -Os -s -static \
  -municode -mwindows -Wl,--no-insert-timestamp -o Plus31-PadSelect.exe \
  app.cpp app.res.o -lbcrypt -lole32 -luuid -lcomctl32 -lshell32 -lgdi32 -luser32
"$CXX" -std=c++17 -DUNICODE -D_UNICODE -Wall -Wextra -Werror -Os -s -static \
  -municode -Wl,--no-insert-timestamp -o test_core.exe test_core.cpp -lbcrypt
