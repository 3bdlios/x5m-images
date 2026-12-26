# SPDX-License-Identifier: GPL-3.0-only
# Copyright 2026 FARES3NZI.
SUMMARY = "amlx5m boot system: X5M Boot in Enigma2, start confirmation and clean shutdown of the slot"
DESCRIPTION = "The slot side of amlx5m: the X5M Boot plugin (version, update from the X5M feed, \
boot menu settings), amlx5m-update, amlx5m-ok (Enigma2 started) and amlx5m-sync (clean shutdown)."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${UNPACKDIR}/amlx5m/COPYING;md5=1ebbd3e34237af26da5dc08a4e440464"

SRC_URI = "file://amlx5m/"
PV = "${@open(d.expand('${THISDIR}/files/amlx5m/VERSION')).read().strip()}"

inherit allarch update-rc.d

S = "${UNPACKDIR}/amlx5m"
INITSCRIPT_PACKAGES = "${PN}"
INITSCRIPT_NAME:${PN} = "amlx5m-ok"
INITSCRIPT_PARAMS:${PN} = "start 99 3 ."

E2 = "${libdir}/enigma2/python/Plugins/SystemPlugins/X5MBoot"

do_install() {
	install -d ${D}${E2} ${D}${bindir} ${D}${libdir}/amlx5m/amlx5m ${D}${sysconfdir}/init.d ${D}${sysconfdir}/opkg
	for f in __init__.py plugin.py plugin.png plugin-fhd.png; do
		install -m 0644 ${S}/enigma2/X5MBoot/$f ${D}${E2}/$f
	done
	install -m 0755 ${S}/slot/amlx5m-update ${D}${bindir}/amlx5m-update
	for f in update.py android.py storage.py; do
		install -m 0644 ${S}/lib/amlx5m/$f ${D}${libdir}/amlx5m/amlx5m/$f
	done
	: > ${D}${libdir}/amlx5m/amlx5m/__init__.py
	install -m 0755 ${S}/slot/amlx5m-ok ${D}${sysconfdir}/init.d/amlx5m-ok
	install -m 0755 ${S}/slot/amlx5m-sync ${D}${sysconfdir}/init.d/amlx5m-sync
	# "openatv-all" in the name: the update screen then ignores errors of the other feeds
	echo "src/gz openatv-all-x5m https://raw.githubusercontent.com/3bdlios/x5m-images/main/feed-8.0.1" > ${D}${sysconfdir}/opkg/x5m-feed.conf
}

# amlx5m-sync runs at shutdown and reboot (runlevels 0 and 6).
pkg_postinst:${PN}:append() {
	if [ -n "$D" ]; then OPT="-r $D"; else OPT=""; fi
	update-rc.d $OPT amlx5m-sync start 88 0 6 . >/dev/null
}
pkg_postrm:${PN}:append() {
	update-rc.d -f amlx5m-sync remove >/dev/null || true
}

FILES:${PN} = "${E2} ${bindir}/amlx5m-update ${libdir}/amlx5m ${sysconfdir}/init.d ${sysconfdir}/opkg/x5m-feed.conf"
CONFFILES:${PN} = "${sysconfdir}/opkg/x5m-feed.conf"
RDEPENDS:${PN} = "python3-core x5m-base"
