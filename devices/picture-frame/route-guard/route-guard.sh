#!/system/bin/sh
# Default-route guard on the picture frame (k8s-homelab devices/picture-frame/). Started at boot by
# its own line in /system/bin/install-recovery.sh, after the watchdog's and the settings guard's.
#
# The deferred-Wi-Fi boot fixes (upstream frame-wifidefer.sh and frame-fixmac.sh) bring wlan0 down
# and up to set the AIC8800's MAC and to restart Wi-Fi when it looks dead. A raw link flap drops the
# kernel's IPv4 default route, and Android does not put it back: it still holds the gateway in its
# LinkProperties, so from its side the route is there. The frame then keeps its address and DNS (the
# DNS servers are on the frame's own subnet, so they still answer) but cannot route off that subnet,
# so it resolves the ImmichFrame server yet cannot reach it; the app fails and the watchdog reboots,
# in a loop a reboot never clears because the next boot strips the route the same way.
#
# This reconciles the kernel to Android's own record. Once every INTERVAL_S, if $IFACE has an IPv4
# address but no default route, it reads the gateway Android learned from DHCP - never a hardcoded
# value - and adds it back, then reads the table back to confirm. It acts only when the default
# route is MISSING; a wrong one it leaves to Android. Run "route-guard.sh once" for a single pass
# (used to test it). DRY_RUN=1 logs "would add" instead of changing the table. It logs to logcat
# (tag RouteGuard) and $D/route-guard.log, kept short.
D=/data/local/route-guard
TAG=RouteGuard
IFACE=${IFACE:-wlan0}
INTERVAL_S=${INTERVAL_S:-15}
DRY_RUN=${DRY_RUN:-0}

note() {
    log -t "$TAG" "$*"
    echo "$(date '+%F %T') $*" >> $D/route-guard.log
    if [ "$(wc -l < $D/route-guard.log 2>/dev/null)" -gt 200 ]; then
        tail -n 100 $D/route-guard.log > $D/route-guard.log.new && mv $D/route-guard.log.new $D/route-guard.log
    fi
}

has_ip()      { ip -4 addr show "$IFACE" 2>/dev/null | grep -q 'inet '; }
has_default() { ip route 2>/dev/null | grep -q "^default .* dev $IFACE"; }

# The gateway Android learned, from its live link state first, then its stored DHCP result. Never a
# hardcoded value: if Android knows no gateway, say so and change nothing.
learned_gw() {
    r=$(dumpsys connectivity 2>/dev/null | grep -o "0.0.0.0/0 -> [0-9.]* $IFACE" | head -n 1)
    r=${r#0.0.0.0/0 -> }; r=${r% $IFACE}
    case "$r" in *.*.*.*) echo "$r"; return;; esac
    r=$(dumpsys wifi 2>/dev/null | grep -o 'Gateway [0-9.]*' | head -n 1)
    r=${r#Gateway }
    case "$r" in *.*.*.*) echo "$r";; esac
}

reconcile() {
    has_ip || { laststate=noip; return; }
    if has_default; then
        [ "$laststate" != ok ] && note "default route present"
        laststate=ok; return
    fi
    gw=$(learned_gw)
    if [ -z "$gw" ]; then
        [ "$laststate" != nogw ] && note "no default route and no gateway known for $IFACE; cannot restore"
        laststate=nogw; return
    fi
    if [ "$DRY_RUN" = 1 ]; then
        note "would add default via $gw dev $IFACE"; laststate=dry; return
    fi
    ip route add default via "$gw" dev "$IFACE" 2>/dev/null
    if has_default; then
        note "default route was missing; restored via $gw dev $IFACE"
    else
        note "default route missing; 'ip route add default via $gw dev $IFACE' did not take"
    fi
    laststate=acted
}

laststate=
if [ "$1" = once ]; then reconcile; exit 0; fi
note "started (iface $IFACE, interval ${INTERVAL_S}s, dry run $DRY_RUN)"
while true; do
    reconcile
    sleep "$INTERVAL_S"
done
