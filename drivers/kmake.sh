#!/bin/sh
# Builds the modules against a prepared kernel tree, outside of OE (the image uses the recipe x5m-kmods).
#   KERNEL=<linux source> OUT=<its build folder> CROSS_COMPILE=aarch64-oe-linux- ./kmake.sh M=$PWD modules
exec make -C "${KERNEL:?}" O="${OUT:?}" ARCH=arm64 CROSS_COMPILE="${CROSS_COMPILE:?}" LOCALVERSION= "$@"
