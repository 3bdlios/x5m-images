# SPDX-License-Identifier: GPL-2.0-only
# X5M: the AV1 decoder of the S905X5M, as in openATV's SC2 image. Copyright 2026 FARES3NZI.
EXTRA_OEMAKE:append:x5m = " CONFIG_AMLOGIC_MEDIA_VDEC_AV1=m"
KERNEL_MODULE_AUTOLOAD:append:x5m = " amvdec_av1"
# The microcode predates the driver's efficiency mode (no sequence header is found with it).
KERNEL_MODULE_PROBECONF:append:x5m = " amvdec_av1"
module_conf_amvdec_av1:x5m = "options amvdec_av1 efficiency_mode=0"
do_compile:append:x5m() {
	test -s "${S}/drivers/frame_provider/decoder/vav1/amvdec_av1.ko" || bbfatal "Kbuild did not produce amvdec_av1.ko"
}
# The second picture goes to its own layer, not to the one of the main picture.
FILESEXTRAPATHS:prepend := "${THISDIR}/gtx-media-modules-x5m:"
SRC_URI:append:x5m = " file://0001-media-vdec-keep-the-configured-path-off-pip-and-mosaic.patch"
PR:append:x5m = ".2"
