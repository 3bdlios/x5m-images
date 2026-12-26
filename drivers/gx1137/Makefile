# X5M GX1137 tuner: our bridge (bridge.c) around the vendor's GX1137 core (gx1137-core.o,
# taken unchanged from the vendor's aml_media.ko), and the Enigma2 NIM metadata.
obj-m += gx1137_x5m.o x5m_nim.o
gx1137_x5m-y := bridge.o gx1137-core.o
x5m_nim-y := nim-metadata.o
ccflags-y += -I$(srctree)/common_drivers/include
