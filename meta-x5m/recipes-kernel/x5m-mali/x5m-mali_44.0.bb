# SPDX-License-Identifier: GPL-2.0-only
# Copyright 2026 FARES3NZI (recipe).
SUMMARY = "Mali-G310 (CSF) kernel driver of the S905X5M"
DESCRIPTION = "The driver source of gtx-mali, built for GPUs with the command stream frontend. \
Installed under its own name; x5m-gpu loads it with the firmware of the box's Android."
require recipes-kernel/gtx-mali/gtx-mali_44.0.bb
COMPATIBLE_MACHINE = "^x5m$"
PR = "r0"
GTX_MALI_DIR := "${@os.path.dirname(bb.utils.which(d.getVar('BBPATH'), 'recipes-kernel/gtx-mali/gtx-mali_44.0.bb'))}"
FILESEXTRAPATHS:prepend := "${GTX_MALI_DIR}/gtx-mali:"
SRC_URI:append = " file://0001-one-image-for-bifrost-and-csf.patch;patchdir=../../../.."

# No exports: nothing uses them, and they would clash with those of mali_kbase.
EXTRA_OEMAKE:remove = "CONFIG_MALI_CSF_SUPPORT=n KCFLAGS=-DCONFIG_MALI_LOW_MEM=0"
EXTRA_OEMAKE += "CONFIG_MALI_CSF_SUPPORT=y 'KCFLAGS=-DCONFIG_MALI_LOW_MEM=0 -D__DISABLE_EXPORTS'"
KERNEL_MODULE_AUTOLOAD:remove = "mali_kbase"

do_configure:prepend() {
	find ${S}/midgard -name Kbuild -exec sed -i -E \
		-e 's/^( *)mali_kbase-(y|\$)/\1mali_kbase_csf-\2/' \
		-e 's/\+= mali_kbase\.o$/+= mali_kbase_csf.o/' {} +
	# The box's own device tree names the G310 "arm,mali-midgard".
	f=${S}/midgard/mali_kbase_core_linux.c
	grep -q 'X5M device tree' $f || sed -i \
		'/{ \.compatible = "arm,mali-valhall-csf" },/a\						    { .compatible = "arm,mali-midgard" }, /* X5M device tree */' $f
	grep -q 'X5M device tree' $f || bbfatal "device tree name of the GPU not added"
}
RDEPENDS:${PN} += "kernel-module-mali-kbase-csf"
