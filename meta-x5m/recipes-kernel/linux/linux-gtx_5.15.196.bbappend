# SPDX-License-Identifier: GPL-3.0-only
# X5M kernel. Copyright 2026 FARES3NZI.
# The machine names of other boot systems become amlx5m in the kernel's own code (device
# tree compatibles the drivers look for; the X5M device tree carries none of them, so the
# drivers behave the same). Device tree sources of other boxes are not built: the X5M image
# uses the box's own device tree (dtb.img).
do_x5m_names() {
	cd ${S}
	for f in $(grep -rlE 'amlx[34]sd' --include='*.c' --include='*.h' --include='Kconfig' --include='Makefile' \
	           drivers include sound common_drivers 2>/dev/null); do
		case "$f" in */dts/*) continue ;; esac
		sed -i -e 's/oe-alliance,amlx[34]sd/x5m,amlx5m/g' -e 's/amlx[34]sd/amlx5m/g' "$f"
	done
}
do_x5m_names[dirs] = "${S}"
addtask x5m_names after do_patch before do_configure

# Recordings and timeshift play on demux 16 too (0101). The second picture runs on when it is
# late (0102). The OSD in every HDMI mode, its size setting, /proc/stb (0103).
# Live TV, streams and recordings of one channel share its PIDs (streaming to a PC while watching).
FILESEXTRAPATHS:prepend:x5m := "${THISDIR}/linux-gtx-x5m:"
SRC_URI:append:x5m = " file://0100-media-sc2-demux-share-a-pid-between-the-feeds.patch \
    file://0101-media-sc2-demux-play-files-on-every-demux.patch \
    file://0102-media-videosync-keep-within-the-queue.patch \
    file://0103-drivers-x5m-display-and-proc-stb.patch \
    file://0104-x5m-hdmi-phy-state-and-colour.patch \
    file://0105-x5m-2160p-second-picture.patch \
    file://0106-x5m-hdmi-colour-that-fits.patch"
PR:append:x5m = ".5"
