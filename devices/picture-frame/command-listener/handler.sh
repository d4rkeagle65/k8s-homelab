#!/system/bin/sh
# One HTTP request from command-listener.sh (nc -L runs this per connection; stdin/stdout = socket).
# Reads the request line and headers, checks X-Token against $D/token, runs the command against the
# native ImmichFrame app, and writes a minimal HTTP response. Commands (from homeassistant
# configuration.yaml): next, back, pause, mute, reboot. next/back are the app's left/right swipes
# (next = swipe left); pause is a centre tap (the app has no documented pause key - best effort);
# mute toggles media volume; reboot reboots. Unknown path -> 404, bad/missing token -> 401.
D=/data/local/command-listener
TOKEN=$(cat $D/token 2>/dev/null)
CR=$(printf '\r')

read -r method path proto
xtoken=
while IFS= read -r line; do
    line=${line%$CR}
    [ -z "$line" ] && break
    case "$line" in
        [Xx]-[Tt][Oo][Kk][Ee][Nn]:*)
            xtoken=${line#*:}
            xtoken=${xtoken# }
            ;;
    esac
done
cmd=${path%$CR}
cmd=${cmd#/}
cmd=${cmd%%\?*}

reply() { printf 'HTTP/1.0 %s\r\nContent-Type: text/plain\r\nContent-Length: 0\r\nConnection: close\r\n\r\n' "$1"; }

if [ -z "$TOKEN" ] || [ "$xtoken" != "$TOKEN" ]; then
    reply '401 Unauthorized'
    log -t CommandListener "rejected $method /$cmd (bad or missing token)"
    exit 0
fi

case "$cmd" in
    next)   input swipe 650 640 150 640 300; reply '200 OK' ;;
    back)   input swipe 150 640 650 640 300; reply '200 OK' ;;
    pause)  input tap 400 640;               reply '200 OK' ;;
    mute)   input keyevent 164;              reply '200 OK' ;;
    reboot) reply '200 OK'; ( sleep 1; reboot ) >/dev/null 2>&1 & ;;
    *)      reply '404 Not Found'; log -t CommandListener "unknown command /$cmd"; exit 0 ;;
esac
log -t CommandListener "ran /$cmd"
exit 0
