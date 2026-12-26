# SPDX-License-Identifier: GPL-2.0-only
# X5M audio route. Copyright 2026 FARES3NZI.
# On the S905X5M the HDMI PCM is device 1 (TDM-B, i2s2hdmi), not device 2 (here the analog
# output). It takes three changes, one alone gives no sound:
# - the PCM device hw:0,1
# - "HDMITX Audio Source Select" on Tdm_B (3), not on Spdif (0)
# - no "SPDIF Audio Sync PTS": the kernel paces the S/PDIF driver only, with it the stream
#   starts over all the time; dreamaudiod's own sync (softSync) places the audio
# SPDIF-over-HDMI (HBR, device 0, Spdif_b) is unchanged. Only on the x5m machine.
PR:x5m = "r6"
do_x5m_audio_route() {
	:
}
do_x5m_audio_route:x5m() {
	f=${S}/dreamaudiod.cpp
	sed -i -e 's#: "hw:0,2";#: "hw:0,1";#' \
		-e 's#"HDMITX Audio Source Select", hbr ? 1 : 0)#"HDMITX Audio Source Select", hbr ? 1 : 3)#' \
		-e 's#"HDMITX Audio Source Select", 0);#"HDMITX Audio Source Select", 3);#' \
		-e 's#if (m_ctl \&\& p != 2) {#if (m_ctl \&\& hbr) {#' $f
	for line in ': "hw:0,1";' 'hbr ? 1 : 3)' '"HDMITX Audio Source Select", 3);' 'if (m_ctl && hbr) {'; do
		grep -qF "$line" $f || bbfatal "audio route: '$line' is missing in dreamaudiod.cpp"
	done
}
do_x5m_audio_route[dirs] = "${S}"
addtask x5m_audio_route after do_unpack before do_configure
