# SPDX-License-Identifier: GPL-3.0-only
# X5M sound configuration. Copyright 2026 FARES3NZI.
# The default output stays hw:0,2 (TDM-C): plugins play there, the sound of the channel has
# hw:0,1 (TDM-B) for itself, and HDMI follows the one that was started last.
# An output that is not in use reads as muted. Stored at shutdown and restored at the start,
# that kept audio plugins silent.
do_install:append:x5m() {
	grep -q 'slave.pcm "hw:0,2"' ${D}${sysconfdir}/asound.conf || bbfatal "asound.conf: the output of the plugins is not hw:0,2"
	f=${D}${sysconfdir}/init.d/alsa-state
	u='[ ! -s /var/lib/alsa/asound.state ] || sed -i "/name .TDMOUT_[A-D] Mute/,/value /s/value true/value false/" /var/lib/alsa/asound.state'
	awk -v u="$u" '{ print } /^asound_restore\(\)/ { print "\t" u } /asound.state store$/ { print "\t\t" u }' $f > ${WORKDIR}/alsa-state.x5m
	cat ${WORKDIR}/alsa-state.x5m > $f
	[ "$(grep -c 'TDMOUT_' $f)" = 2 ] || bbfatal "alsa-state: init script changed"
	sh -n $f
}
