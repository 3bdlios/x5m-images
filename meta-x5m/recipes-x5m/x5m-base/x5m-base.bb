# SPDX-License-Identifier: GPL-3.0-only
# Copyright 2026 FARES3NZI.
SUMMARY = "X5M fixes for S905X5M boxes"
DESCRIPTION = "Boot medium for Enigma2 MultiBoot, restart into amlx5m, the remote control taught \
in amlx5m, the video decoder firmware through the TEE, screenshots with the video, \
the audio route, the media disk and the CPU clock."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
PACKAGE_ARCH = "${MACHINE_ARCH}"
COMPATIBLE_MACHINE = "^x5m$"
PV = "1.2.2"

SRC_URI = "file://src/ file://x5m-multiboot file://x5m-reboot file://x5m-ir-keymap file://81-x5m-remote.rules \
    file://x5m-video file://x5m-autostart file://ir-wakeup.py file://x5m-cpufreq file://x5m-hdd file://NOTICE file://NOTICE-FARES3NZI.txt \
    file://BINARY-ATTRIBUTION-FARES3NZI.json file://prebuilt/libx5m-record-route.so file://prebuilt/grab-chipset \
    file://X5MTimeshiftCompat/ file://x5m-look/ file://amlx5m/slot/x5m-video-init.py"
FILESEXTRAPATHS:prepend := "${THISDIR}/../amlx5m-boot/files:"
S = "${UNPACKDIR}"

X5M = "${libdir}/x5m"
TS = "${libdir}/enigma2/python/Plugins/SystemPlugins/X5MTimeshiftCompat"

do_compile() {
	for lib in audio-route grab; do
		${CC} ${CFLAGS} ${LDFLAGS} -shared -fPIC -o libx5m-$lib.so ${S}/src/$lib.c ${S}/src/copyright.c
	done
}

do_install() {
	install -d ${D}${X5M} ${D}${sysconfdir}/init.d ${D}${sbindir} ${D}${sysconfdir}/udev/rules.d ${D}${TS} ${D}${docdir}/x5m
	for lib in audio-route grab; do
		install -m 0755 libx5m-$lib.so ${D}${X5M}/
	done
	# timeshift recording route: the tested build, its source is still to be matched
	install -m 0755 ${S}/prebuilt/libx5m-record-route.so ${D}${X5M}/
	install -m 0644 ${S}/prebuilt/grab-chipset ${S}/NOTICE-FARES3NZI.txt ${S}/BINARY-ATTRIBUTION-FARES3NZI.json ${D}${X5M}/
	install -m 0755 ${S}/amlx5m/slot/x5m-video-init.py ${D}${X5M}/video-init.py
	install -m 0755 ${S}/ir-wakeup.py ${D}${X5M}/ir-wakeup.py
	install -m 0644 ${S}/NOTICE ${D}${docdir}/x5m/NOTICE
	for s in x5m-multiboot x5m-reboot x5m-video x5m-cpufreq x5m-hdd; do
		install -m 0755 ${S}/$s ${D}${sysconfdir}/init.d/$s
	done
	ln -s x5m-reboot ${D}${sysconfdir}/init.d/x5m-reboot-prepare
	install -m 0755 ${S}/x5m-autostart ${D}${sbindir}/x5m-autostart
	install -m 0755 ${S}/x5m-ir-keymap ${D}${sbindir}/x5m-ir-keymap
	install -m 0644 ${S}/81-x5m-remote.rules ${D}${sysconfdir}/udev/rules.d/
	install -m 0644 ${S}/X5MTimeshiftCompat/*.py ${D}${TS}/
	# the look of the X5M plugins (amlx5m-boot, x5m-drivers)
	install -d ${D}${libdir}/enigma2/python/Components ${D}${datadir}/enigma2/x5m/1080 ${D}${datadir}/enigma2/x5m/720
	install -m 0644 ${S}/x5m-look/X5MLook.py ${D}${libdir}/enigma2/python/Components/
	for size in 1080 720; do install -m 0644 ${S}/x5m-look/images/$size/*.png ${D}${datadir}/enigma2/x5m/$size/; done
	# start order: video firmware before the boot logo (S06bootlogo sorts before S06x5m-video), boot medium before Enigma2
	install -d ${D}${sysconfdir}/rcS.d ${D}${sysconfdir}/rc3.d ${D}${sysconfdir}/rc6.d
	ln -s ../init.d/x5m-video ${D}${sysconfdir}/rcS.d/S05x5m-video
	ln -s ../init.d/x5m-hdd ${D}${sysconfdir}/rcS.d/S30x5m-hdd
	ln -s ../init.d/x5m-multiboot ${D}${sysconfdir}/rcS.d/S41x5m-multiboot
	ln -s ../init.d/x5m-cpufreq ${D}${sysconfdir}/rc3.d/S99x5m-cpufreq
	ln -s ../init.d/x5m-reboot-prepare ${D}${sysconfdir}/rc6.d/S35x5m-reboot-prepare
	ln -s ../init.d/x5m-reboot ${D}${sysconfdir}/rc6.d/S89x5m-reboot
}

FILES:${PN} = "${X5M} ${sysconfdir} ${sbindir} ${TS} ${docdir}/x5m ${libdir}/enigma2/python/Components ${datadir}/enigma2/x5m"
INSANE_SKIP:${PN} = "already-stripped ldflags"
RDEPENDS:${PN} = "python3-core python3-ctypes util-linux-blkid ir-keytable x5m-video-firmware \
    kernel-module-meson-ir kernel-module-ir-nec-decoder kernel-module-ir-rc5-decoder kernel-module-ir-rc6-decoder \
    kernel-module-ir-sony-decoder kernel-module-ir-jvc-decoder kernel-module-ir-sanyo-decoder \
    kernel-module-ir-sharp-decoder kernel-module-ir-rcmm-decoder kernel-module-ir-xmp-decoder"

# Images of 2026-12-25: a broken PAM line of samba-common kept every password from being changed.
pkg_postinst:${PN}:append() {
	if [ -z "$D" ] && [ -f ${sysconfdir}/pam.d/common-password ]; then
		sed -i 's/^-e password/password/' ${sysconfdir}/pam.d/common-password
	fi
	# ssh-copy-id stores the key in /etc/dropbear for this server, dropbear reads ~/.ssh.
	k=$D/home/root/.ssh/authorized_keys
	if [ -d $D/home/root ] && [ ! -e $k ] && [ ! -L $k ]; then
		mkdir -p $D/home/root/.ssh && chmod 700 $D/home/root/.ssh
		ln -s /etc/dropbear/authorized_keys $k
	fi
}
