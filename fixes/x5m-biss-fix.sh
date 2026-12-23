#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# X5M: BISS fix (x5m-ca 1.0.4). Copyright 2026 FARES3NZI.
# BISS channels (constant CW, ECM PID 0x1FFF) descramble on S905X5M boxes, on the TV and in
# streams (browser, VLC). Installs x5m-ca from the X5M feed and restarts the softcam.
# إصلاح شفرة البيس لأجهزة S905X5M: على الشاشة وفي البث (المتصفح وVLC).
#
#   wget -qO- https://raw.githubusercontent.com/3bdlios/x5m-images/main/fixes/x5m-biss-fix.sh | sh

FEED="src/gz x5m https://raw.githubusercontent.com/3bdlios/x5m-images/main/feed"

say() { echo "X5M: $*"; }

if ! grep -qa "s7d" /proc/device-tree/compatible 2>/dev/null; then
	say "this fix is for S905X5M boxes only / هذا الإصلاح لأجهزة S905X5M فقط"
	exit 1
fi
if [ "$(uname -r)" != 5.15.196 ]; then
	say "kernel $(uname -r): the X5M drivers are built for 5.15.196 / النواة غير متوافقة"
	exit 1
fi

[ -f /etc/opkg/x5m-feed.conf ] || echo "$FEED" > /etc/opkg/x5m-feed.conf
say "updating the package lists / تحديث قوائم الحزم..."
opkg update >/dev/null 2>&1 || { say "no internet / لا يوجد اتصال"; exit 1; }
say "installing x5m-ca / تثبيت x5m-ca..."
opkg install x5m-ca || { say "installation failed / فشل التثبيت"; exit 1; }

version=$(opkg list-installed x5m-ca | awk '{print $3}')
if [ -x /etc/init.d/softcam ]; then
	/etc/init.d/softcam restart >/dev/null 2>&1
	say "softcam restarted / تمت إعادة تشغيل الكام"
fi
say "done: x5m-ca $version / تم التثبيت"
