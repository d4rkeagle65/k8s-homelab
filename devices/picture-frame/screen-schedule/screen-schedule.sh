#!/system/bin/sh
# Screen schedule on the picture frame (k8s-homelab devices/picture-frame/). Started at boot from its
# own line in /system/bin/install-recovery.sh, after the route guard's.
#
# Turns the panel backlight off overnight and on in the morning WITHOUT sleeping Android. This board
# cannot be woken once it sleeps - the power key is remapped to mute (see "The power button as mute"),
# touch does not wake it from suspend, and Wi-Fi drops so neither adb nor a local timer can reach it;
# only a power cycle recovers it. So a real sleep/wake is unusable for a schedule. Instead this writes
# the Allwinner backlight level directly (/sys/class/disp/disp/attr/lcdbl): 0 is dark, a positive
# value is lit. The device stays Awake, so the network, the other boot components, the watchdog (which
# sees the app still in front and does not reboot) and this loop all keep running, and morning is
# instant.
#
# OFF_HOUR..ON_HOUR, local time (the frame runs America/New_York, kept by frame-timesync), is the dark
# window. In it the backlight is forced to 0 every INTERVAL_S, so a stray change is undone within a
# cycle; the day level seen just before dark is saved to $D/day-level and restored at ON_HOUR (or
# ON_LEVEL if none is saved). In the lit window it only un-blanks a screen left dark, leaving Android's
# own brightness alone otherwise. Logs state changes to logcat (tag ScreenSchedule) and
# $D/screen-schedule.log.
D=/data/local/screen-schedule
TAG=ScreenSchedule
BL=/sys/class/disp/disp/attr/lcdbl
OFF_HOUR=${OFF_HOUR:-20}
ON_HOUR=${ON_HOUR:-7}
ON_LEVEL=${ON_LEVEL:-11}
INTERVAL_S=${INTERVAL_S:-30}

note() {
    log -t "$TAG" "$*"
    echo "$(date '+%F %T') $*" >> $D/screen-schedule.log
    if [ "$(wc -l < $D/screen-schedule.log 2>/dev/null)" -gt 200 ]; then
        tail -n 100 $D/screen-schedule.log > $D/screen-schedule.log.new && mv $D/screen-schedule.log.new $D/screen-schedule.log
    fi
}

# Current backlight level; command substitution drops the trailing newline, and the node has no CR.
bl_get() { cat "$BL" 2>/dev/null; }

# Local hour as a base-10 integer (strip the leading zero so 08/09 are not read as octal).
hour_now() { h=$(date +%H); h=${h#0}; [ -z "$h" ] && h=0; echo "$h"; }

in_dark_window() {
    h=$(hour_now)
    [ "$h" -ge "$OFF_HOUR" ] || [ "$h" -lt "$ON_HOUR" ]
}

laststate=
note "started (dark ${OFF_HOUR}:00-${ON_HOUR}:00 local, restore level ${ON_LEVEL}, every ${INTERVAL_S}s)"
while true; do
    cur=$(bl_get)
    if in_dark_window; then
        if [ -n "$cur" ] && [ "$cur" != 0 ]; then
            echo "$cur" > $D/day-level
            echo 0 > "$BL" 2>/dev/null
            [ "$laststate" != dark ] && note "dark window: backlight off (saved day level $cur)"
            laststate=dark
        fi
    else
        if [ "$cur" = 0 ]; then
            lvl=$(cat $D/day-level 2>/dev/null); [ -z "$lvl" ] && lvl=$ON_LEVEL
            echo "$lvl" > "$BL" 2>/dev/null
            note "lit window: backlight on ($lvl)"
            laststate=lit
        elif [ "$laststate" != lit ]; then
            note "lit window: leaving backlight to the system ($cur)"
            laststate=lit
        fi
    fi
    sleep "$INTERVAL_S"
done
