#!/usr/bin/env python3
"""Compile actual v3.1 C sources with tiny host-side I/O shims. Requires Linux, Python 3, GCC/Clang.
Usage: python3 run.py /path/to/sd2snes-3.1
The source tree is never modified. Test files are private to TemporaryDirectory.
"""
# SPDX-License-Identifier: GPL-2.0-only
from pathlib import Path
from tempfile import TemporaryDirectory
import os, sys, subprocess, shutil, hashlib

here = Path(__file__).resolve().parent
src = Path(sys.argv[1]).resolve() / "src"
units = "cfg.c cfgload.c gameopt.c yaml.c scratch.c strutil.c".split()
headers = "cfg.h cfgint.h cfglist.h gameopt.h yaml.h scratch.h util.h snes.h fontname.h".split()
with TemporaryDirectory(dir=here) as temp:
    d = Path(temp)
    source_hash = hashlib.sha256()
    for file in units + headers:
        shutil.copyfile(src/file, d/file)
        source_hash.update((d/file).read_bytes())
    if source_hash.hexdigest() != "bb043e06edd53cc0bd3aab1fd0995ae0571756c4363364d9b30efd8f375c2868":
        raise SystemExit("Unexpected upstream sources. Use v3.1 (LF line endings).")
    for stub in "config.h ff.h fileops.h uart.h fpga_spi.h memory.h smc.h rtc.h".split():
        (d/stub).write_text('#include "host.h"\n')
    for file in ('host.h', 'check.c'):
        shutil.copyfile(here/file, d/file)
    flags = ["-std=gnu11", "-O1", "-g", "-ffunction-sections", "-fdata-sections",
             "-Wl,--gc-sections", "-Werror=implicit-function-declaration"]
    if os.environ.get("QA_SANITIZE"):
        flags += ["-no-pie", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
    subprocess.run([os.environ.get("CC","cc"), *flags, *units, "check.c", "-o", "test"], cwd=d, check=True)
    subprocess.run([str(d/'test')], cwd=d, check=True, stdout=subprocess.DEVNULL)
