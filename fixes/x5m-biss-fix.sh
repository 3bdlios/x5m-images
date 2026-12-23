#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# X5M: BISS fix (x5m-ca 1.0.4). Copyright 2026 FARES3NZI.
# BISS channels (constant CW, ECM PID 0x1FFF) descramble on S905X5M boxes, on the TV and in
# streams (browser, VLC). Installs x5m-ca (and what it needs) from the X5M feed and restarts
# the softcam. Works even when other feeds of the box fail ("opkg update" not needed).
# إصلاح شفرة البيس لأجهزة S905X5M: على الشاشة وفي البث (المتصفح وVLC).
#
#   wget -qO- https://raw.githubusercontent.com/3bdlios/x5m-images/main/fixes/x5m-biss-fix.sh | sh

FEED=https://raw.githubusercontent.com/3bdlios/x5m-images/main/feed
TMP=/tmp/x5m-fix
say() { echo "X5M: $*"; }

if ! grep -qa "s7d" /proc/device-tree/compatible 2>/dev/null; then
	say "this fix is for S905X5M boxes only / هذا الإصلاح لأجهزة S905X5M فقط"
	exit 1
fi
if [ "$(uname -r)" != 5.15.196 ]; then
	say "kernel $(uname -r): the X5M drivers are built for 5.15.196 / النواة غير متوافقة"
	exit 1
fi

rm -rf "$TMP"; mkdir -p "$TMP"
if ! wget -q -O "$TMP/Packages" "$FEED/Packages"; then
	say "cannot read the X5M feed / تعذر قراءة فيد X5M:"
	wget -O /dev/null "$FEED/Packages" 2>&1 | tail -n 2
	say "check the date of the box (date): $(date) / تأكد من تاريخ الجهاز"
	exit 1
fi

# x5m-ca and the X5M packages it depends on that are not installed yet
field() { awk -v p="$1" -v f="$2:" '$1=="Package:"{x=($2==p)} x && $1==f{sub(/^[^:]*: */,""); print; exit}' "$TMP/Packages"; }
installed() { opkg list-installed "$1" 2>/dev/null | grep -q "^$1 "; }
want="x5m-ca"
for dep in $(field x5m-ca Depends | tr ',' ' '); do
	case "$dep" in x5m-*|amlx5m-*) installed "$dep" || want="$dep $want" ;; esac
done
files=""
for p in $want; do
	f=$(field "$p" Filename)
	[ -n "$f" ] || { say "$p not in the feed / غير موجودة في الفيد"; exit 1; }
	say "downloading $f / تنزيل"
	wget -q -O "$TMP/$f" "$FEED/$f" || { say "download failed: $f / فشل التنزيل"; exit 1; }
	files="$files $TMP/$f"
done

[ -f /etc/opkg/x5m-feed.conf ] || echo "src/gz x5m $FEED" > /etc/opkg/x5m-feed.conf
say "installing / تثبيت: $want"
if ! opkg install --force-reinstall $files; then
	say "installation failed (see above) / فشل التثبيت"
	exit 1
fi
rm -rf "$TMP"

[ -x /etc/init.d/x5m-ca ] && /etc/init.d/x5m-ca start >/dev/null 2>&1
if [ -x /etc/init.d/softcam ]; then
	/etc/init.d/softcam restart >/dev/null 2>&1
	say "softcam restarted / تمت إعادة تشغيل الكام"
fi
say "done: $(opkg list-installed x5m-ca) / تم التثبيت"
