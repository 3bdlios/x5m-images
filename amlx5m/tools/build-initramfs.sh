#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
# Build time: the amlx5m initramfs. The base is the generic userland of an openATV amlx4sd
# initramfs (busybox, Python, libdrm, kernel modules); every file of the amlx3sd boot
# system is removed and the amlx5m files are added.
#
# Usage: build-initramfs.sh base-initrd.gz out-initrd.gz [workdir]
set -e
src=$(cd "$(dirname "$0")/.." && pwd)
base=$1
out=$2
work=${3:-$(mktemp -d)}
rd=$work/rd
state=$work/fakeroot.state
rm -rf "$rd"
mkdir -p "$rd"
: > "$state"

fakeroot -i "$state" -s "$state" sh -c "cd '$rd' && gzip -dc '$base' | cpio -idm --quiet"

fakeroot -i "$state" -s "$state" sh -e -c "
cd '$rd'
# amlx3sd (openATV): boot script, menu, UI library, HDMI tool, network script, own modules
rm -rf init usr/lib/amlx3sd usr/lib/libamlx3sd-ui.so usr/sbin/gtx-hdmimode sbin/amlx3sd-network
rm -f lib/modules/*/extra/amlx3sd_*.ko
# amlx5m
install -m 755 -o 0 -g 0 '$src/init' init
mkdir -p usr/lib/amlx5m/amlx5m usr/share/amlx5m
for f in '$src'/lib/amlx5m/*.py; do install -m 644 -o 0 -g 0 \"\$f\" usr/lib/amlx5m/amlx5m/; done
install -m 644 -o 0 -g 0 '$src/share/amlx5m-font.bin' usr/share/amlx5m/
install -m 644 -o 0 -g 0 '$src/VERSION' usr/share/amlx5m/version
echo amlx5m > etc/hostname
"
fakeroot -i "$state" sh -c "cd '$rd' && find . | LC_ALL=C sort | cpio -o -H newc --quiet" | gzip -9n > "$out"
echo "$out: $(stat -c %s "$out") bytes"
