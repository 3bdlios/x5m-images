#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# X5M packages. Copyright 2026 FARES3NZI.
#
# Builds the X5M packages into out/:
#   amlx5m-boot   the X5M Boot plugin of Enigma2 and the slot side of amlx5m
#   x5m-base      X5M fixes: video firmware (TEE), OSD scaling, screenshots, audio route,
#                 media disk, boot speed, box name; x5m-guard keeps the fixes in
#                 openATV files after feed updates
#   x5m-ca        hardware descrambler (SC2) for every softcam
#   x5m-drivers   tuner GX1137, front display, Wi-Fi 8189fs / ath10k, autofs4
#
# Inputs: stage-box/ (files of the reference box), ../amlx5m (boot system sources),
# /media/user/XCONN/kernel (kernel modules built with openATV's GCC).
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
AMLX5M=$HERE/../amlx5m
BOX=$HERE/stage-box
K=/media/user/XCONN/kernel
STRIP=$K/toolbin/strip
KVER=5.15.196
WORK=$HERE/work
OUT=$HERE/out
VERSION=1.0.2

rm -rf "$WORK" "$OUT"
mkdir -p "$WORK" "$OUT"

control() { # package architecture description [extra fields]
	mkdir -p "$WORK/$1/CONTROL"
	{
		echo "Package: $1"
		echo "Version: $VERSION"
		echo "Architecture: $2"
		echo "Maintainer: FARES3NZI <3bdlios@gmail.com>"
		echo "Section: base"
		echo "Priority: optional"
		echo "Homepage: https://github.com/3bdlios/x5m-images"
		echo "Source: https://github.com/3bdlios/x5m-images"
		echo "Description: $3"
		[ -z "$4" ] || printf '%b\n' "$4"
	} > "$WORK/$1/CONTROL/control"
}

put() { # package source destination [mode]
	mkdir -p "$(dirname "$WORK/$1/$3")"
	cp "$2" "$WORK/$1/$3"
	chmod "${4:-644}" "$WORK/$1/$3"
}

module() { # package built module destination
	mkdir -p "$(dirname "$WORK/$1/$3")"
	"$STRIP" --strip-debug -o "$WORK/$1/$3" "$2"
	chmod 644 "$WORK/$1/$3"
}

script() { # package name (stdin: the script)
	cat > "$WORK/$1/CONTROL/$2"
	chmod 755 "$WORK/$1/CONTROL/$2"
}

# ---------------------------------------------------------------- amlx5m-boot
P=amlx5m-boot
control $P all "amlx5m boot system: X5M Boot in Enigma2 (version, update from the X5M feed, boot menu), start confirmation and clean shutdown of the slot" \
	"Depends: python3-core\nLicense: GPL-3.0-only"
E2=usr/lib/enigma2/python/Plugins/SystemPlugins/X5MBoot
for f in __init__.py plugin.py plugin.png plugin-fhd.png; do put $P "$AMLX5M/enigma2/X5MBoot/$f" "$E2/$f"; done
put $P "$AMLX5M/slot/amlx5m-update" usr/bin/amlx5m-update 755
for f in update.py android.py storage.py; do put $P "$AMLX5M/lib/amlx5m/$f" usr/lib/amlx5m/amlx5m/$f; done
printf '' > "$WORK/$P/usr/lib/amlx5m/amlx5m/__init__.py"
put $P "$AMLX5M/slot/amlx5m-ok" etc/init.d/amlx5m-ok 755
put $P "$AMLX5M/slot/amlx5m-sync" etc/init.d/amlx5m-sync 755
mkdir -p "$WORK/$P/etc/opkg"
echo "src/gz x5m https://raw.githubusercontent.com/3bdlios/x5m-images/main/feed" > "$WORK/$P/etc/opkg/x5m-feed.conf"
script $P postinst <<'EOF'
#!/bin/sh
[ -n "$D" ] && OPT="-r $D" || OPT=""
update-rc.d $OPT amlx5m-ok start 99 3 . >/dev/null
update-rc.d $OPT amlx5m-sync start 88 0 6 . >/dev/null
exit 0
EOF
script $P postrm <<'EOF'
#!/bin/sh
[ "$1" = remove ] || exit 0
[ -n "$D" ] && OPT="-f -r $D" || OPT="-f"
update-rc.d $OPT amlx5m-ok remove >/dev/null
update-rc.d $OPT amlx5m-sync remove >/dev/null
exit 0
EOF

# ---------------------------------------------------------------- x5m-base
P=x5m-base
control $P aarch64 "X5M fixes for S905X5M boxes: video firmware through the TEE, OSD scaling, screenshots with the video, audio route, media disk, boot speed and the box name X5M" \
	"Depends: python3-core\nLicense: GPL-3.0-only"
for f in libx5m-audio-route.so libx5m-grab.so libx5m-osd-scale.so libx5m-record-route.so grab-chipset; do
	put $P "$BOX/usr/lib/x5m/$f" usr/lib/x5m/$f 755
done
for f in NOTICE-FARES3NZI.txt BINARY-ATTRIBUTION-FARES3NZI.json; do put $P "$BOX/usr/lib/x5m/$f" usr/lib/x5m/$f; done
for f in 526fc4fc-7ee6-4a12-96e3-83da9565bce8.ta libteec.so.1.0.0 libtee_preload_fw.so video_ucode.bin; do
	put $P "$BOX/usr/lib/x5m/tee/$f" usr/lib/x5m/tee/$f
done
for f in tee_preload_fw tee-supplicant; do put $P "$BOX/usr/lib/x5m/tee/$f" usr/lib/x5m/tee/$f 755; done
put $P "$AMLX5M/slot/x5m-video-init.py" usr/lib/x5m/video-init.py 755
put $P "$HERE/x5m-base/etc/init.d/x5m-guard" etc/init.d/x5m-guard 755
put $P "$BOX/etc/init.d/x5m-hdd" etc/init.d/x5m-hdd 755
put $P "$BOX/etc/init.d/x5m-boot-cleanup" etc/init.d/x5m-boot-cleanup 755
TS=usr/lib/enigma2/python/Plugins/SystemPlugins/X5MTimeshiftCompat
put $P "$BOX/$TS/__init__.py" $TS/__init__.py
put $P "$BOX/$TS/plugin.py" $TS/plugin.py
put $P "$BOX/usr/share/doc/x5m/NOTICE" usr/share/doc/x5m/NOTICE
script $P postinst <<'EOF'
#!/bin/sh
[ -n "$D" ] && OPT="-r $D" || OPT=""
update-rc.d $OPT x5m-guard start 02 S . >/dev/null
update-rc.d $OPT x5m-hdd start 30 S . >/dev/null
update-rc.d $OPT x5m-boot-cleanup start 99 3 . >/dev/null
# on the box: the fixes now; in an image build they come at the first start
[ -n "$D" ] || /etc/init.d/x5m-guard start
exit 0
EOF
script $P prerm <<'EOF'
#!/bin/sh
[ -n "$D" ] || /etc/init.d/x5m-guard stop
exit 0
EOF
script $P postrm <<'EOF'
#!/bin/sh
[ "$1" = remove ] || exit 0
[ -n "$D" ] && OPT="-f -r $D" || OPT="-f"
for s in x5m-guard x5m-hdd x5m-boot-cleanup; do update-rc.d $OPT $s remove >/dev/null; done
exit 0
EOF

# ---------------------------------------------------------------- x5m-ca
P=x5m-ca
control $P aarch64 "X5M hardware descrambler: the SC2 key table (x5m_seckey) and the CA bridge for every softcam on S905X5M boxes" \
	"Depends: x5m-base\nLicense: GPL-2.0-only"
module $P "$K/x5m-drivers/seckey/x5m_seckey.ko" usr/lib/x5m/ca/x5m_seckey.ko
put $P "$BOX/usr/lib/x5m/ca/libx5m-ca-sc2.so" usr/lib/x5m/ca/libx5m-ca-sc2.so 755
put $P "$BOX/etc/init.d/x5m-ca" etc/init.d/x5m-ca 755
script $P postinst <<'EOF'
#!/bin/sh
[ -n "$D" ] && OPT="-r $D" || OPT=""
update-rc.d $OPT x5m-ca start 39 S . >/dev/null
[ -n "$D" ] || /etc/init.d/x5m-ca start
exit 0
EOF
script $P prerm <<'EOF'
#!/bin/sh
[ -n "$D" ] || /etc/init.d/x5m-ca stop
exit 0
EOF
script $P postrm <<'EOF'
#!/bin/sh
[ "$1" = remove ] || exit 0
[ -n "$D" ] && OPT="-f -r $D" || OPT="-f"
update-rc.d $OPT x5m-ca remove >/dev/null
exit 0
EOF

# ---------------------------------------------------------------- x5m-drivers
P=x5m-drivers
control $P aarch64 "X5M kernel drivers for openATV $KVER: tuner GX1137 (with the vendor core), front display FD650/HT1628/AiP1944 with the X5M Front Display plugin, Wi-Fi RTL8189FS and QCA9377 (ath10k), autofs4" \
	"Depends: x5m-base, amlx5m-boot\nRecommends: linux-firmware-ath10k-qca9377\nLicense: GPL-2.0-only"
module $P "$K/x5m-drivers/gx1137/gx1137_x5m.ko" usr/lib/x5m/gx1137/gx1137_x5m.ko
module $P "$K/x5m-drivers/gx1137/x5m_nim.ko" usr/lib/x5m/gx1137/x5m_nim.ko
put $P "$BOX/etc/init.d/x5m-tuner" etc/init.d/x5m-tuner 755
put $P "$HERE/x5m-drivers/etc/init.d/x5m-frontpanel" etc/init.d/x5m-frontpanel 755
put $P "$HERE/x5m-drivers/usr/lib/x5m/frontpanel.py" usr/lib/x5m/frontpanel.py 755
FD=usr/lib/enigma2/python/Plugins/SystemPlugins/X5MFrontDisplay
for f in __init__.py plugin.py plugin.png; do put $P "$HERE/x5m-drivers/$FD/$f" $FD/$f; done
M=lib/modules/$KVER/updates/x5m
module $P "$K/x5m-drivers/display/x5m_display.ko" $M/x5m_display.ko
module $P "$K/rtl8189fs/8189fs.ko" $M/8189fs.ko
module $P "$K/out-1221/drivers/net/wireless/ath/ath10k/ath10k_core.ko" $M/ath10k_core.ko
module $P "$K/out-1221/drivers/net/wireless/ath/ath10k/ath10k_sdio.ko" $M/ath10k_sdio.ko
module $P "$K/out-1221/fs/autofs/autofs4.ko" $M/autofs4.ko
mkdir -p "$WORK/$P/etc/modprobe.d"
printf '# X5M: x5m_display drives the front display\nblacklist amlx3sd_fd650\n' > "$WORK/$P/etc/modprobe.d/x5m-display.conf"
script $P postinst <<'EOF'
#!/bin/sh
[ -n "$D" ] && OPT="-r $D" || OPT=""
update-rc.d $OPT x5m-tuner start 81 S . >/dev/null
update-rc.d $OPT x5m-frontpanel start 50 S . >/dev/null
if [ -n "$D" ]; then depmod -a -b "$D" 5.15.196 2>/dev/null || true; else depmod -a 5.15.196; fi
exit 0
EOF
script $P postrm <<'EOF'
#!/bin/sh
[ "$1" = remove ] || exit 0
[ -n "$D" ] && OPT="-f -r $D" || OPT="-f"
update-rc.d $OPT x5m-tuner remove >/dev/null
update-rc.d $OPT x5m-frontpanel remove >/dev/null
[ -n "$D" ] || depmod -a 5.15.196
exit 0
EOF

for p in amlx5m-boot x5m-base x5m-ca x5m-drivers; do
	python3 "$HERE/mkipk.py" "$WORK/$p" "$OUT"
done
