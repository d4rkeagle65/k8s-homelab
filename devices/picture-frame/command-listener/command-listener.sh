#!/system/bin/sh
# Home Assistant command listener on the picture frame (k8s-homelab devices/picture-frame/). Started
# at boot from its own line in /system/bin/install-recovery.sh, after the screen schedule's.
#
# Home Assistant POSTs http://<frame>:8766/<command> with header "X-Token: <token>" (the HA config is
# in homeassistant configuration.yaml's rest_command). Home HQ used to answer this; it no longer runs
# (KIOSK starts the native app now), so this stands in. It listens with toybox nc in server mode
# (-L runs handler.sh per connection, stdin/stdout = the socket) and acts on the NATIVE app, so
# next/back/pause work against the slideshow in front, not a hidden WebView.
#
# The token is in $D/token (mode 600), written from the cluster Secret picture-frame (never in git),
# and checked by handler.sh. Plain HTTP on the IoT network, workers-only via the firewall, as before;
# the token is the protection (a plain compare - not constant-time, which does not matter on a
# firewalled LAN link). Logs to logcat (tag CommandListener) and $D/command-listener.log.
D=/data/local/command-listener
TAG=CommandListener
PORT=${PORT:-8766}

note() {
    log -t "$TAG" "$*"
    echo "$(date '+%F %T') $*" >> $D/command-listener.log
    if [ "$(wc -l < $D/command-listener.log 2>/dev/null)" -gt 200 ]; then
        tail -n 100 $D/command-listener.log > $D/command-listener.log.new && mv $D/command-listener.log.new $D/command-listener.log
    fi
}

if [ ! -s $D/token ]; then
    note "no token file at $D/token; refusing to listen (every request would be unauthorized)"
    exit 0
fi

note "started (port $PORT)"
while true; do
    # Use toybox's nc explicitly: the firmware also has a BSD nc (first on PATH at boot) that rejects
    # -L. -L re-listens per connection and runs the handler with the socket as its stdio; the port
    # must come BEFORE -L, which takes the rest of the line as the command. Bind all interfaces so
    # Home Assistant reaches it on the frame's Wi-Fi address. This loop only restarts nc if it exits.
    /system/bin/toybox nc -s 0.0.0.0 -p "$PORT" -L /system/bin/sh "$D/handler.sh"
    note "nc exited; restarting in 2s"
    sleep 2
done
