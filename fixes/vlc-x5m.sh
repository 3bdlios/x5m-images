#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# X5M: VLC settings for X5M streams (Linux). Copyright 2026 FARES3NZI.
# 1. Video decoded by the CPU (hardware decoding through VDPAU on Intel shows a black screen).
# 2. Deinterlacing "Yadif 2x" (still pictures do not shake): the default method fails on 10-bit 4:2:2 feeds (black screen).
# إعدادات VLC لبث X5M: فك الفيديو بالمعالج، وإزالة التداخل بطريقة Yadif 2x.
#
#   wget -qO- https://raw.githubusercontent.com/3bdlios/x5m-images/main/fixes/vlc-x5m.sh | sh
F="${XDG_CONFIG_HOME:-$HOME/.config}/vlc/vlcrc"
mkdir -p "$(dirname "$F")"
[ -f "$F" ] && cp -p "$F" "$F.before-x5m"
set_opt() { # key value
	if [ -f "$F" ] && grep -q "^#\?$1=" "$F"; then
		sed -i "s/^#\?$1=.*/$1=$2/" "$F"
	else
		printf '%s=%s\n' "$1" "$2" >> "$F"
	fi
}
set_opt avcodec-hw none
set_opt deinterlace-mode yadif2x
echo "X5M: VLC ready (close VLC and open it again) / تم ضبط VLC، أغلقه وافتحه من جديد"
