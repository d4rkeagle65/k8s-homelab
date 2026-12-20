# The living-room picture frame

An AiMOR 10" Wi-Fi photo frame, rebuilt as a kiosk that shows ImmichFrame
(`kubernetes/prod/apps/immich/immichframe/`). Underneath it is a PF1007L board (Allwinner A33,
`astar-m86_8723cs`), Android 6.0.1, AiMOR firmware 0.20260113. Everything here comes from
[wesbos/photo-frame-dashboard](https://github.com/wesbos/photo-frame-dashboard) ("upstream"),
whose `docs/allwinner-a33-pf1007l.md` is the full guide; this page records what this frame runs
and the order to set it up again. Its address, MAC and name are in NetBox and Kea, never here.

**What displays now is the native ImmichFrame Android app** (`com.immichframe.immichframe`), set as the
Android Home app (a preferred `HOME` activity, picked from the "Select a Home app" chooser) and pointed at
the in-cluster ImmichFrame server in its own settings (which hold the server address and an access secret).
It supersedes the **Home HQ WebView** kiosk that the "Setting it up again", "Home HQ patch" and command-listener
sections below still describe: Home HQ is still installed, but the boot fixes no longer start it -
`frame-boot.conf` `KIOSK` now names the native app (below), so a lost Home default brings the native app back,
not Home HQ. The watchdog, the settings guard and the route guard all act on the native app. The native app
binds a local port at launch and does not free it when its activity is only recreated, so launching it while a
stale instance is still alive throws `EADDRINUSE`: `am force-stop com.immichframe.immichframe` first, then start it.

**Home Assistant control works through the command listener.** The `picture_frame_*` scripts POST to
TCP 8766, now answered by `command-listener/` (below), not Home HQ, which no longer runs. It acts on
the native app in front, so all five - `next`, `back`, `pause`, `mute`, `reboot` - take effect
(`next`/`back` are the app's left/right swipes, `pause` a centre tap). The native-app install itself
(sideloading the APK) is not written down here - only its effect on what runs is reflected below.

## How it is set up

| Part | State |
|---|---|
| ADB | Over Wi-Fi on port 5555 (`persist.adb.tcp.port=5555`, so it survives reboots). It runs as root with no authentication. |
| Vendor apps | Disabled: `com.efercro.os.aimor` (the stock launcher, which keeps an unencrypted connection a vendor server can run root commands through), `com.DeviceTest`, `com.yhk.qeota` (the vendor updater). |
| WebView | 106.0.5249.126 (the stock 44 can't run ImmichFrame's page). |
| Launchers | The native ImmichFrame app (`com.immichframe.immichframe`) is the Home app (preferred `HOME`), so it stays in front. Home HQ (`com.wesbos.homehq`, upstream's `dashboard/kiosk`) is still installed and still launched at boot but lingers behind. Rootless Launcher stays installed as the way back to Settings. Firefox is installed, unused. |
| Kiosk display | The native ImmichFrame app, configured in its own settings with the ImmichFrame server address and an access secret. (Home HQ's saved URL - the same address as a web page - drove the earlier kiosk.) |
| Boot fixes | Upstream's `scripts/pf1007l-boot` (`install.sh apply`): `MAC` (a fixed Wi-Fi MAC, made from the serial number), `NTP_SERVER` (a local time server), `WIFI_DEFER=1`, `POWER_FIX=1` (it runs on a charger above 500 mA), `IGNORE_IPV6_RA=1`, `KIOSK` set to the native ImmichFrame app (started only if the Home chooser shows at boot, i.e. the Home default was lost; was Home HQ), `ADB_ALLOW` empty. |
| SSH | Dropbear on port 22, key-only, for root; the key allowed is the Termix bastion's (`bastion_ssh_keys`), in `/system/etc/dropbear/authorized_keys`, and Termix reaches it through NetBox (below). |
| Watchdog | `watchdog/watchdog.sh`, started at boot: reboots the frame when the kiosk app (the native ImmichFrame app, per `watchdog/package`) is dead or stuck (below). |
| Settings guard | `settings-guard/settings-guard.sh`, started at boot: when the native app's settings screen opens (a stray up/down swipe), sends BACK to return to the slideshow (below). |
| Route guard | `route-guard/route-guard.sh`, started at boot: re-adds the IPv4 default route when a Wi-Fi link flap from the boot fixes drops it, so the frame can still route off its own subnet to the server (below). |
| Screen schedule | `screen-schedule/screen-schedule.sh`, started at boot: blanks the panel backlight overnight (20:00-07:00 local) and restores it in the morning, without sleeping Android (below). |
| Command listener | `command-listener/command-listener.sh`, started at boot: answers Home Assistant's `POST :8766/<cmd>` (token-checked) and acts on the native app - `next`/`back`/`pause`/`mute`/`reboot` (below). Replaced Home HQ's listener. |
| Home Assistant | **Working** via the command listener above. Scripts `picture_frame_next`, `_back`, `_pause`, `_mute`, `_reboot` POST to TCP 8766. `ha_iot_setup.py` doesn't add the frame as an ADB device: Home Assistant's ADB library gets one connection from this firmware's adbd, which then stops answering anyone. |

## Setting it up again

Run every `adb` command from a pod on a worker, not from a PC: the frame then sees the
worker's address, as it does Home Assistant's. A throwaway one, deleted on exit:

```sh
kubectl run adb --rm -it --restart=Never --image=alpine:3.22 -- sh -c "apk add -q android-tools git bash perl-utils && git clone https://github.com/wesbos/photo-frame-dashboard.git /work/pfd && cd /work/pfd && exec bash"
adb connect <frame-address>:5555
```

1. **Root ADB over Wi-Fi.** Upstream's guide, section 1, lists the routes for a frame without
   it. With ADB up, keep it on across reboots:
   `adb shell setprop persist.adb.tcp.port 5555`.
2. **Back up** (upstream's guide, section 4) before changing anything.
3. **A launcher first, then the vendor apps off** (section 5): install Rootless Launcher, check
   Settings is reachable from it, then
   `adb shell pm disable com.efercro.os.aimor`, `com.DeviceTest` and `com.yhk.qeota`. Wait for
   `/data/system/users/0/package-restrictions.xml` to show them `enabled="2"` before rebooting,
   or the change is lost.
4. **WebView 106** (section 6).
5. **Boot fixes:** in `scripts/pf1007l-boot`, copy `frame-boot.conf.example` to
   `frame-boot.conf` and set the values in the table above, then `bash install.sh check`,
   `bash install.sh apply`, reboot, `bash install.sh verify`. Run it with `bash`: Alpine's `sh`
   can't read the script. The fixed MAC is new to the network: put it on the frame's NetBox
   interface and its Kea reservation, or the frame gets a different address.
6. **Home HQ**, built from upstream's `dashboard/kiosk` with this folder's patch (below):
   ```sh
   git apply <this repo>/devices/picture-frame/homehq-swipe-mute.patch
   bash dashboard/kiosk/build.sh
   adb install -r dashboard/kiosk/build/homehq.apk
   adb shell am start -n com.wesbos.homehq/.MainActivity --es url https://<immichframe-address>/
   adb shell am start -n com.wesbos.homehq/.MainActivity --ez home true --ez swipe true --ez mute_at_start true
   adb shell am start -n com.wesbos.homehq/.MainActivity --es command_token <PICTURE-FRAME-COMMAND-TOKEN>
   adb shell input keyevent KEYCODE_HOME
   ```
   Pick Home HQ and **Always** on the frame (Android 6 has no `cmd package set-home-activity`).
   Set the URL with `--es url`: a URL opened as a link (`-a android.intent.action.VIEW -d`) is
   shown but not saved, and the next boot goes back to Home HQ's default page.
7. **The power button as mute** (below).
8. **Home Assistant:** its Kea reservation keeps the address in Key Vault's `PICTURE-FRAME-ADDRESS`;
   the token is `PICTURE-FRAME-COMMAND-TOKEN`, the same value as step 6's. Home Assistant
   reaches the frame through the firewall rule that lets the workers reach the IoT devices,
   which needs TCP 8766. Check: run the script `picture_frame_next` and see the photo change.

9. **SSH** (below).
10. **The watchdog** (below).
11. **The route guard** (below).
12. **The screen schedule** (below).
13. **The command listener** (below).

Check the result:

```sh
adb shell dumpsys activity activities | grep mFocusedActivity   # com.wesbos.homehq/...
adb shell pm list packages -d                                   # the three vendor apps
adb shell getprop persist.adb.tcp.port                          # 5555
```

`adb exec-out screencap` returns a black image on this board even while the panel shows the
page: look at the frame itself.

## Home HQ patch: swipe, mute, reload and commands

`homehq-swipe-mute.patch` applies to upstream's `dashboard/kiosk/src/com/wesbos/homehq/MainActivity.java`
(written against upstream commit `df9f399`):

- **Swipe** (`--ez swipe true`, saved like `menu_button`): a one-finger sideways swipe of at
  least 120 px within 0.8 s sends the page Right (swipe left) or Left (swipe right), which
  ImmichFrame steps with; the tap underneath is cancelled, so one swipe moves one photo. Off by
  default, as a page that scrolls sideways would get both.
- **Mute:** the volume-mute key toggles media's mute, with Android's volume panel shown, and the
  volume keys adjust media rather than the ringer.
- **Reload once Wi-Fi is up:** the boot fixes start Wi-Fi about 20 s after Home HQ, and WebView
  shows the page from its cache meanwhile, which counts as loaded while the page's own requests
  fail: ImmichFrame stayed black until reloaded by hand. A page that finished without Wi-Fi is
  reloaded once, 3 s after Wi-Fi connects.
- **Muted at start** (`--ez mute_at_start true`, saved): Android forgets mute at a reboot, so
  Home HQ mutes media each time it starts, which as the Home app is once per boot. The power
  button unmutes.
- **Commands** (`--es command_token <token>`, saved; an empty token turns them off): Home HQ
  listens on TCP 8766 for `POST /next`, `/back`, `/pause`, `/mute` and `/reboot` with the header
  `X-Token: <token>`, compared in constant time. Next, back and pause send the page Right, Left
  and Space, as ImmichFrame's keyboard shortcuts; mute is the same toggle as the power button;
  reboot runs `su 0 reboot` (the firmware's `su` is AOSP's: `su <uid> <command>`, no `-c`;
  its error, if any, is logged). Anything else answers 401, 404 or 405 and is logged without the
  token. Plain HTTP on the IoT network: the token is the protection.

It compiles with upstream's `build.sh`. If a later upstream change makes it not apply, re-apply
its hunks by hand.

## SSH (Dropbear)

`dropbear/build.sh` builds Dropbear 2026.94 with Android's NDK (r30, API 23) in a throwaway
Debian container: against Android's C library, so it finds root without an `/etc/passwd`, with
password logins compiled out, and with Dropbear's own list of allowed shells holding only
`/system/bin/sh` (Android's list doesn't have it, and Dropbear then refuses root: "invalid
shell"). The source tarball's SHA-256 is
`e098034a843699200c8c977a991fff73159735bf795d5f72ef672c41a6b1ae81`. On the frame, `/data/local/ssh/` (mode 700) holds `dropbear`, `dropbearkey`, `start.sh` from
this folder and the host key it makes on its first run. The allowed keys, the public keys in
`bastion_ssh_keys` (`ansible/group_vars/all.yml`), are in `/system/etc/dropbear/authorized_keys`
(root, 600), which `-D` points Dropbear at: Dropbear refuses a key file unless every folder from
it up to `/` is root's and not group-writable, and `/data` is `system`'s and group-writable.
Changing the keys means remounting `/system` read-write.

```sh
adb shell "mkdir -p /data/local/ssh && chmod 700 /data/local/ssh"
adb push dropbear dropbearkey devices/picture-frame/dropbear/start.sh /data/local/ssh/
adb push authorized_keys /data/local/tmp/authorized_keys
adb shell "cd /data/local/ssh && chmod 755 dropbear dropbearkey start.sh"
adb shell "mount -o remount,rw /system && mkdir -p /system/etc/dropbear && cp /data/local/tmp/authorized_keys /system/etc/dropbear/ && chown -R root:root /system/etc/dropbear && chmod 755 /system/etc/dropbear && chmod 600 /system/etc/dropbear/authorized_keys; mount -o remount,ro /system; rm /data/local/tmp/authorized_keys"
```

To see why a login is refused, stop the running one and run
`dropbear -r <host key> -D /system/etc/dropbear -p 22 -F` in an `adb shell` kept open: it logs
to the terminal (there is no `-E` without syslog).

It starts at boot from its own line in `/system/bin/install-recovery.sh`, right before the
boot fixes' `exec` line (nothing after an `exec` runs). Back the file up to
`/data/local/ssh/install-recovery.sh.before` first, and keep it `root:root`, mode 750:

```
/system/bin/sh /data/local/ssh/start.sh &  # Dropbear SSH (k8s-homelab devices/picture-frame)
```

The boot fixes' `install.sh apply` keeps that line; their `uninstall` puts back their own copy of
the file, without it. `start.sh` redirects Dropbear's output: without that, an `adb shell` that
runs it waits on the daemon for good.

Termix: the frame's NetBox device carries the tag `bastion-key` and the local context
`{"termix_user": "root"}`; Termix's hourly sync then adds it by its primary address. The
workers reach it on TCP 22 through the same firewall rule as 8766.

## The watchdog

The board's Mali GPU driver can hang with Home HQ's RenderThread stuck inside it
(`_mali_osk_wait_queue_wait_event`, state D): Android kills Home HQ but the stuck thread keeps
the process a zombie, so Home HQ can't start again, Rootless Launcher shows instead, and port
8766 still accepts commands nothing carries out. Only a reboot clears it.

`watchdog/watchdog.sh` (in `/data/local/watchdog/`, mode 700) checks once a minute, with the
screen on, and reboots when the kiosk app has been dead or a zombie for 3 minutes, or alive but
not in front for 20 (time enough to use Settings through Rootless Launcher). The app is Home HQ,
or the package named in `/data/local/watchdog/package` (one line), read when the watchdog
starts: another kiosk app, such as ImmichFrame's own, can be tried as the Home app without
reboots. Never within 5 minutes of
boot nor 30 minutes of its last reboot, recorded in `last-reboot` there so it holds across boots.
It logs each change of state to `watchdog.log` there and to logcat (tag `HomeHQWatchdog`). Its
limits are environment variables at the top of the script; `DRY_RUN=1` logs "would reboot"
instead.

It starts from its own line in `/system/bin/install-recovery.sh`, after Dropbear's and before
the boot fixes' `exec`, added the same way (the previous file in
`/data/local/watchdog/install-recovery.sh.before-watchdog`):

```
/system/bin/sh /data/local/watchdog/watchdog.sh &  # Home HQ watchdog (k8s-homelab devices/picture-frame)
```

Start it again by rebooting: a copy started from `adb shell`, even with `nohup` or `setsid`,
doesn't reliably outlive the session. Find a running copy by its exact command line from a
script file pushed to the frame, not a one-line `adb shell` loop, which matches its own
command line.

## The settings guard

A stray up/down swipe opens the native app's `SettingsActivity` and strands the frame there, off
the slideshow. The app offers no way to lock or disable that gesture, and disabling the activity
(`pm disable`) crashes the app - its swipe handler calls `startActivity` with no error handling.
Left/right swipes stay within `MainActivity` and remain the normal next/previous.

`settings-guard/settings-guard.sh` (in `/data/local/settings-guard/`, mode 755) watches `logcat`
(event-driven, no polling) for the activity-manager line that marks settings launching
(`START ... cmp=com.immichframe.immichframe/.SettingsActivity`). On each one - after confirming
settings is really in front, so it never backs out of the slideshow - it sends `input keyevent 4`
(BACK), returning to the slideshow in about a second with no reload. It logs to logcat (tag
`ImmichSettingsGuard`).

It starts at boot from its own line in `/system/bin/install-recovery.sh`, after the watchdog's and
before the boot fixes' `exec`, added the same way (the previous file in
`/data/local/settings-guard/install-recovery.sh.before-guard`):

```
/system/bin/sh /data/local/settings-guard/settings-guard.sh &  # ImmichFrame settings guard (k8s-homelab devices/picture-frame)
```

Start it by rebooting, as with the watchdog. Confirm it is running and working:

```sh
adb shell "for p in /proc/[0-9]*/cmdline; do cat \$p 2>/dev/null | tr '\0' ' '; echo; done" | grep settings-guard
adb shell logcat -d | grep ImmichSettingsGuard   # "started", then "settings opened -> BACK" after a swipe
```

## The route guard

`route-guard/route-guard.sh` (in `/data/local/route-guard/`, mode 700) runs at boot and re-adds the
IPv4 default route whenever it goes missing. The deferred-Wi-Fi boot fixes flap `wlan0` (down/up to
set the MAC, and `svc wifi disable`/`enable` to restart a dead radio); a flap drops the kernel's
default route, and Android does not restore it because it still holds the gateway in its
LinkProperties. The frame keeps its address and DNS (the DNS servers sit on its own subnet, so they
still answer) but can no longer route off that subnet, so it resolves the ImmichFrame server yet
cannot reach it, and the watchdog then reboots in a loop a reboot never clears. Every `INTERVAL_S`
(15 s) the guard checks `wlan0`: with an address but no default route, it reads the gateway Android
learned from DHCP (`dumpsys connectivity`, then `dumpsys wifi`; never a hardcoded value) and adds it,
reading the table back to confirm. It acts only when the default route is missing; a wrong one it
leaves to Android. `DRY_RUN=1` logs "would add" instead; its limits are environment variables at the
top of the script.

It starts at boot from its own line in `/system/bin/install-recovery.sh`, after the settings guard's
and before the boot fixes' `exec`, added the same way (the previous file in
`/data/local/route-guard/install-recovery.sh.before-routeguard`):

```
/system/bin/sh /data/local/route-guard/route-guard.sh &  # default-route guard (k8s-homelab devices/picture-frame)
```

Start it by rebooting, as with the watchdog. Test the logic without a reboot by dropping the route
and running one pass (`once` does a single reconcile and exits):

```sh
adb shell "ip route del default; sh /data/local/route-guard/route-guard.sh once; ip route | grep default"
adb shell logcat -d | grep RouteGuard   # "restored via <gateway> dev wlan0"
```

## The screen schedule

`screen-schedule/screen-schedule.sh` (in `/data/local/screen-schedule/`, mode 700) blanks the panel
overnight and restores it in the morning **without sleeping Android**. A real sleep is unusable on this
board: once asleep the power key (remapped to mute) and touch do not wake it and Wi-Fi drops, so
nothing - not adb, not a local timer - can wake it, and only a power cycle recovers it. Instead the
guard writes the Allwinner backlight level directly, `/sys/class/disp/disp/attr/lcdbl` (0 dark, a
positive value lit); the device stays `Awake`, so the network, the other boot components, the watchdog
(which still sees the app in front and does not reboot) and this loop keep running, and morning is
instant.

`OFF_HOUR`..`ON_HOUR` (local time; the frame runs `America/New_York`, kept by `frame-timesync`) is the
dark window, default 20:00-07:00. In it the backlight is forced to 0 every `INTERVAL_S`; the level seen
just before dark is saved to `$D/day-level` and restored at `ON_HOUR` (or `ON_LEVEL` if none is saved).
In the lit window it only un-blanks a screen left dark and otherwise leaves Android's brightness alone.
The hours and levels are environment variables at the top of the script.

It starts at boot from its own line in `/system/bin/install-recovery.sh`, after the route guard's and
before the boot fixes' `exec`, added the same way (the previous file in
`/data/local/screen-schedule/install-recovery.sh.before-screen`):

```
/system/bin/sh /data/local/screen-schedule/screen-schedule.sh &  # screen schedule (k8s-homelab devices/picture-frame)
```

Start it by rebooting, as with the watchdog (a copy started from an `adb shell` does not reliably
outlive the session, and if it dies mid-dark-window the panel is left blank). Confirm it:

```sh
adb shell logcat -d | grep ScreenSchedule           # "started ...", then "dark window ..." / "lit window ..."
adb shell cat /sys/class/disp/disp/attr/lcdbl        # 0 overnight, the day level during the day
```

## The Home Assistant command listener

`command-listener/command-listener.sh` (in `/data/local/command-listener/`, mode 700) answers Home
Assistant's frame commands on TCP 8766 (`homeassistant` `configuration.yaml`: `POST :8766/<cmd>` with
header `X-Token`). Home HQ used to do this; it no longer runs (the native app is what's in front), so
this replaces it and acts on the native app directly, so `next`/`back`/`pause` work on the slideshow
rather than a hidden WebView. It listens with toybox `nc` in server mode (`nc -L` runs `handler.sh`
per connection, stdin/stdout being the socket); `handler.sh` reads the request, checks `X-Token`, and
maps the path to an action: `next`/`back` are the app's left/right swipes, `pause` a centre tap (the
app has no documented pause key - best effort), `mute` toggles media volume (`keyevent 164`), `reboot`
reboots. Unknown path → 404, bad or missing token → 401.

The token is `/data/local/command-listener/token` (mode 600), the same value Home Assistant sends
(`PICTURE_FRAME_COMMAND_TOKEN`); it is **never in git** - write it from the cluster Secret, from a pod
on a worker (the firewall lets only the workers reach 8766):

```sh
adb shell "mkdir -p /data/local/command-listener && chmod 700 /data/local/command-listener"
adb push command-listener.sh handler.sh /data/local/command-listener/
adb shell "chmod 700 /data/local/command-listener/*.sh"
kubectl get secret picture-frame -n homeassistant -o jsonpath='{.data.command-token}' | base64 -d \
  | adb shell "cat > /data/local/command-listener/token && chmod 600 /data/local/command-listener/token"
```

It starts at boot from its own line in `/system/bin/install-recovery.sh`, after the screen schedule's
and before the boot fixes' `exec`, added the same way (the previous file in
`/data/local/command-listener/install-recovery.sh.before-cmd`):

```
/system/bin/sh /data/local/command-listener/command-listener.sh &  # HA command listener (k8s-homelab devices/picture-frame)
```

Start it by rebooting, as with the watchdog. Test from a worker pod (replace `<token>`; a wrong token
must give 401):

```sh
curl -s -o /dev/null -w '%{http_code}\n' -X POST -H "X-Token: <token>" http://<frame-address>:8766/mute   # 200
adb shell logcat -d | grep CommandListener                                                                 # "ran /mute"
```

## The power button as mute

Android gives the power key to the system, never to an app, so the frame's key layout sends it
as `VOLUME_MUTE` instead. The button is input device `axp22-supplyer` (the AXP223 power chip,
`KEY_POWER`, scan code 116), which uses the shared `Generic.kl`; a layout named after the
device takes its place for that device only.

```sh
adb shell mount -o remount,rw /system
adb shell "echo 'key 116   VOLUME_MUTE' > /system/usr/keylayout/axp22-supplyer.kl"
adb shell chmod 644 /system/usr/keylayout/axp22-supplyer.kl
adb shell mount -o remount,ro /system
adb reboot
adb shell dumpsys input | grep -A14 axp22-supplyer | grep KeyLayoutFile   # .../axp22-supplyer.kl
```

No `WAKE` flag: Android 6 doesn't know it and then ignores the whole file (logcat:
`KeyLayoutMap: Expected key flag label`). The button then no longer turns the screen off, and
its long-press power menu is gone. Undo: remove that file (same remount) and reboot.

## Locked down

- **SSH from the workers only**, as for commands: key-only, and the firewall lets only the
  workers (Termix) reach TCP 22.
- **Commands from the workers only**, as for ADB: the token is checked on every request, and
  the firewall lets only the workers reach TCP 8766 on the IoT network.
- **ADB from the workers only:** set `ADB_ALLOW` in `frame-boot.conf` to the smallest range
  covering the Kubernetes workers' addresses (NetBox), then `install.sh apply`. Pods leave the
  cluster with their worker's address (Calico's `natOutgoing`), so Home Assistant and the pod
  above still reach it. Empty for now.
- **The vendor's remote root shell is closed** by disabling `com.efercro.os.aimor` (upstream's
  `docs/aimor-remote-root-shell.md`); re-enabling it reopens it.
