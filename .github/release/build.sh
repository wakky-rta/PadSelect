#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Build on Debian trixie amd64 using the exact Win32-thread MinGW toolchain.
set -euo pipefail
export LC_ALL=C.UTF-8
[[ $(dpkg --print-architecture) == amd64 ]]
mkdir -p build/cache build/sysroot
if (( EUID == 0 )); then
    # Minimal containers need a trust store before the first HTTPS request.
    export CURL_CA_BUNDLE=/tmp/host-ca.crt
    test -s "$CURL_CA_BUNDLE"
    echo 'deb https://deb.debian.org/debian trixie main' > build/host.list
    apt=(apt-get -o "Acquire::https::CaInfo=$CURL_CA_BUNDLE" -o Acquire::Retries=3
        -o "Dir::Etc::sourcelist=$PWD/build/host.list" -o Dir::Etc::sourceparts=-)
    "${apt[@]}" update -o APT::Update::Error-Mode=any
    DEBIAN_FRONTEND=noninteractive "${apt[@]}" install -y --no-install-recommends \
        curl libisl23 libmpc3 libzstd1 zlib1g
fi

while read -r sum file; do
    [[ $sum =~ ^[0-9a-f]{64}$ && $file == pool/main/*.deb ]]
    deb="build/cache/${file##*/}"
    if ! echo "$sum  $deb" | sha256sum --check --status 2>/dev/null; then
        for mirror in deb.debian.org ftp.debian.org ftp.us.debian.org; do
            if curl --proto '=https' --proto-redir '=https' -fsSL --retry 2 \
                --connect-timeout 15 --max-time 150 "https://$mirror/debian/$file" -o "$deb.part" &&
                echo "$sum  $deb.part" | sha256sum --check --status; then
                mv "$deb.part" "$deb"
                break
            fi
        done
    fi
    echo "$sum  $deb" | sha256sum --check
    dpkg-deb -x "$deb" build/sysroot
done < .github/release/toolchain.sha256

export PATH="$PWD/build/sysroot/usr/bin:$PATH"
sh source/win/build.sh
echo '12939d2bae52939da5a7e4ceb626a6d5d88da0aecda38698ea9e4ca8a56f61fe  source/win/Plus31-PadSelect.exe' | sha256sum -c -
x86_64-w64-mingw32-objdump -p source/win/Plus31-PadSelect.exe | grep 'DLL Name'
