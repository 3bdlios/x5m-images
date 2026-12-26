#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# amlx5m: boot system for S905X5M boxes. Copyright 2026 FARES3NZI.
# Build time: the amlx5m initramfs. The base is the generic userland of an openATV initramfs
# for this SoC (busybox, Python, libdrm, kernel modules); every file of openATV's boot
# system is removed and the amlx5m files are added. The module indexes are made again,
# and the result is checked for names other than amlx5m / X5M.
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
# openATV's boot system: boot script, menu, UI library, HDMI tool, network script, own
# modules (all named after it: aml<box>), the library cache that lists its UI library
rm -rf init usr/sbin/gtx-hdmimode etc/ld.so.cache
for f in usr/lib/aml* usr/lib/libaml*-ui.so sbin/aml*-network lib/modules/*/extra/aml*_*.ko; do
    case \$f in */amlx5m*) ;; *) rm -rf \"\$f\" ;; esac
done
rm -f lib/modules/*/extra/modules.order.*
sed -i 's/[[:space:]]aml[a-z0-9]*sd\\b/ amlx5m/g' etc/hosts
# amlx5m
install -m 755 -o 0 -g 0 '$src/init' init
mkdir -p usr/lib/amlx5m/amlx5m usr/share/amlx5m
for f in '$src'/lib/amlx5m/*.py; do install -m 644 -o 0 -g 0 \"\$f\" usr/lib/amlx5m/amlx5m/; done
install -m 644 -o 0 -g 0 '$src/share/amlx5m-font.bin' '$src/share/amlx5m-logos.bin' usr/share/amlx5m/
install -m 644 -o 0 -g 0 '$src/VERSION' usr/share/amlx5m/version
echo amlx5m > etc/hostname
"
# KMODS=<folder with lib/modules>: the modules of our own kernel take the place of the base's
if [ -n "$KMODS" ]; then
    (cd "$rd" && find lib/modules -name '*.ko') | while read -r ko; do
        [ -f "$KMODS/$ko" ] && cat "$KMODS/$ko" > "$rd/$ko" && echo "own module: $ko"
    done
fi
fakeroot -i "$state" -s "$state" sh -c "for k in '$rd'/lib/modules/*; do /sbin/depmod -b '$rd' \$(basename \$k); done"
left=$(cd "$rd" && { find . | grep -i 'amlx[0-9]sd' || :; grep -rlai 'amlx[0-9]sd' . || :; } | grep -v amlx5m | sort -u)
[ -z "$left" ] || echo "warning: other boot system names left in: $(echo $left)"
fakeroot -i "$state" sh -c "cd '$rd' && find . | LC_ALL=C sort | cpio -o -H newc --quiet" | gzip -9n > "$out"
echo "$out: $(stat -c %s "$out") bytes"
