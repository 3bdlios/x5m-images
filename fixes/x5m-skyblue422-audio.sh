#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# X5M: sound for the SkyBlue422 plugin on S905X5M boxes. Copyright 2026 FARES3NZI.
# The plugin's player opens plughw:0,0 itself (its own alsa-lib). On the S905X5M, PCM
# device 0 (TDM-A) goes nowhere and HDMI is device 1: no sound, and the picture lags
# behind the dead audio clock. A small wrapper gives the player its own ALSA file that
# sends plughw:0,N to device 1. The system's sound settings are not changed.
# صوت بلجن SkyBlue422 على أجهزة S905X5M: يوجّه صوت المشغل إلى مخرج HDMI.
#
#   wget -qO- https://raw.githubusercontent.com/3bdlios/x5m-images/main/fixes/x5m-skyblue422-audio.sh | sh
#
# Undo / للرجوع: sh x5m-skyblue422-audio.sh remove

D=/usr/lib/enigma2/python/Plugins/Extensions/SkyBlue422/bin
CONF=/etc/x5m/alsa-hdmi.conf
say() { echo "X5M: $*"; }

if ! grep -qa "s7d" /proc/device-tree/compatible 2>/dev/null; then
	say "this fix is for S905X5M boxes only / هذا الإصلاح لأجهزة S905X5M فقط"; exit 1
fi
[ -d "$D" ] || { say "SkyBlue422 is not installed / البلجن غير مثبت"; exit 1; }

if [ "${1:-}" = remove ]; then
	for b in "$D"/skyblue422_native*.real; do
		[ -f "$b" ] && mv -f "$b" "${b%.real}" && say "restored ${b%.real} / تمت الاستعادة"
	done
	exit 0
fi

mkdir -p /etc/x5m
cat > "$CONF" <<'CONFEOF'
# X5M: ALSA for players that open plughw:0,0 themselves (own alsa-lib, e.g. SkyBlue422).
# S905X5M: PCM device 0 (TDM-A) goes nowhere; HDMI is device 1 (TDM-B, i2s2hdmi).
</usr/share/alsa/alsa.conf>
pcm.!plughw {
	@args [ CARD DEV SUBDEV ]
	@args.CARD { type string default 0 }
	@args.DEV { type integer default 0 }
	@args.SUBDEV { type integer default -1 }
	type plug
	slave.pcm { type hw card $CARD device 1 }
}
CONFEOF
[ -f /etc/x5m/skyblue422.opts ] || : > /etc/x5m/skyblue422.opts

for b in "$D"/skyblue422_native "$D"/skyblue422_native_aarch64; do
	[ -f "$b" ] || continue
	# the player itself stays as .real; an earlier wrapper is only written again
	if ! { [ -f "$b.real" ] && grep -q "X5M" "$b" 2>/dev/null; }; then
		cp -p "$b" "$b.real"
	fi
	cat > "$b.new" <<WRAPEOF
#!/bin/sh
# X5M: sound to HDMI (PCM device 1), see $CONF; extra options in /etc/x5m/skyblue422.opts
ALSA_CONFIG_PATH=$CONF exec $b.real \$(cat /etc/x5m/skyblue422.opts 2>/dev/null) "\$@"
WRAPEOF
	chmod 755 "$b.new" && mv -f "$b.new" "$b"
	say "${b##*/}: sound to HDMI / الصوت إلى HDMI"
done
say "done: start the channel in SkyBlue422 again / تم، أعد تشغيل القناة في البلجن"
