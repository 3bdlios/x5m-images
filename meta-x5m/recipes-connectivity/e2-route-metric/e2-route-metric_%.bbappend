# LAN and Wi-Fi together: the gateway of the cable comes back when the Wi-Fi goes down
# (both DHCP clients write it with the same metric, the second one replaces the first).
FILESEXTRAPATHS:prepend:x5m := "${THISDIR}/files:"
PR:append:x5m = ".1"
