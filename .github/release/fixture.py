# SPDX-License-Identifier: GPL-2.0-only
"""Prepare a verified local menu for tests. Neither file is a release asset."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import zipfile

url = 'https://github.com/ludufre/sd2snes/releases/download/v3.1/sd2snes_firmware_v3.1.zip'
dest = Path(sys.argv[1])
dest.mkdir(parents=True, exist_ok=True)
archive = dest / 'firmware.zip'
if not archive.is_file():
    subprocess.run(['curl', '--proto', '=https', '--proto-redir', '=https', '-fsSL',
                    '--max-time', '120', '--retry', '3', '-o', str(archive), url], check=True)
if sha256(archive.read_bytes()).hexdigest() != 'b1e82c7f1c928b45ca73a4acad82d664ddbd2394a604225ac709863395070b53':
    raise ValueError('Unexpected v3.1 firmware archive')
with zipfile.ZipFile(archive) as z:
    menu = z.read('sd2snes/m3nu.bin')
if sha256(menu).hexdigest() != '5a07494655916c7906f4513d150c70116e001853d273b3a1f61c71f0f3f8c661':
    raise ValueError('Unexpected v3.1 Mk.III image')
(dest / 'm3nu.bin').write_bytes(menu)
print('Verified v3.1 ZIP and Mk.III menu for tests')
