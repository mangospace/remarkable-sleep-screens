#!/bin/sh
# sleepscreens.sh — show a new word-of-the-day sleep screen on a reMarkable 2.
#
# Runs on the tablet (BusyBox sh). Everything it needs lives in /home/root/sleepscreens,
# which survives software updates. Commands:
#   status                 what is installed, today's screen, days left in the batch
#   apply [--no-restart]   switch to today's screen (restarts the interface only if it changed)
#   refill [--force]       download the next batch from GitHub when 7 or fewer days are left
#   daemon                 background loop: on every wake, apply; while awake, refill when due
#   show N                 put screen number N up now (for testing)
#   uninstall [--purge]    remove services and restore the original sleep screen
set -u

SS_HOME="${SS_HOME:-/home/root/sleepscreens}"
[ "${SS_NO_CONFIG:-0}" = 1 ] || { [ -f "$SS_HOME/config" ] && . "$SS_HOME/config"; }
: "${REPO_RAW:=https://raw.githubusercontent.com/mangospace/remarkable-sleep-screens/main}"
: "${TZ_POSIX:=EST5EDT,M3.2.0,M11.1.0}"    # day changes at local midnight (US Eastern by default)
: "${METHOD:=auto}"                         # conf = SleepScreenPath setting, usr = replace system image
: "${REFILL_DAYS:=7}"
: "${XOCHITL_CONF:=/home/root/.config/remarkable/xochitl.conf}"
: "${USR_SUSPENDED:=/usr/share/remarkable/suspended.png}"
: "${SYSTEMD_DIR:=/usr/lib/systemd/system}"  # on the system drive: survives restarts (Paper Pro wipes /etc)
: "${DEVICE:=}"                             # rm2 | paperpro (set by install.sh)
: "${MACHINE_FILE:=/sys/devices/soc0/machine}"
: "${DRYRUN:=0}"                            # 1 = never actually restart the interface
: "${FETCH:=curl}"                           # set by install.sh: curl | gnuwget | gnuwget-nocheck | wget
export TZ="$TZ_POSIX"

SCREENS="$SS_HOME/screens"
CURRENT="$SS_HOME/current.png"
STATE="$SS_HOME/state"
LOG="$SS_HOME/log.txt"
mkdir -p "$SCREENS"

log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"
    [ -t 1 ] && echo "$*"
    if [ "$(wc -l < "$LOG")" -gt 2000 ]; then
        tail -n 1000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
    fi
    return 0
}

# ---------------------------------------------------------------- state

START_DAY=""; APPLIED=""; LAST_REFILL=0
load_state() { [ -f "$STATE" ] && . "$STATE"; return 0; }
load_state

save_state() {
    printf 'START_DAY=%s\nAPPLIED=%s\nLAST_REFILL=%s\n' "$START_DAY" "$APPLIED" "$LAST_REFILL" > "$STATE.tmp" \
        && mv "$STATE.tmp" "$STATE"
}

now() { echo "${NOW_OVERRIDE:-$(date +%s)}"; }

# Days since 1970 in local time, so the screen changes at local midnight.
local_day() {
    z=$(date +%z)                       # e.g. -0500
    sign=$(echo "$z" | cut -c1)
    hh=$(echo "$z" | cut -c2-3 | sed 's/^0//')
    mm=$(echo "$z" | cut -c4-5 | sed 's/^0//')
    off=$(( ${hh:-0} * 3600 + ${mm:-0} * 60 ))
    [ "$sign" = "-" ] && off=$(( -off ))
    echo $(( ($(now) + off) / 86400 ))
}

day_number() {                          # 1 on the first day, 2 the next, ...
    [ -n "$START_DAY" ] || { START_DAY=$(local_day); save_state; }
    n=$(( $(local_day) - START_DAY + 1 ))
    [ "$n" -lt 1 ] && n=1
    echo "$n"
}

list_screens() { ls -1 "$SCREENS" 2>/dev/null | grep '^[0-9][0-9][0-9]*-.*\.png$' | sort -n; }

max_downloaded() {
    m=$(list_screens | sed -n 's/^0*\([0-9][0-9]*\)-.*/\1/p' | sort -n | tail -n 1)
    echo "${m:-0}"
}

# The file for day N; if that batch hasn't arrived yet, loop through what we have.
screen_for_day() {
    n=$1
    f=$(list_screens | grep "^$(printf '%03d' "$n")-" | head -n 1)
    if [ -z "$f" ]; then
        count=$(list_screens | wc -l)
        [ "$count" -gt 0 ] || return 1
        idx=$(( (n - 1) % count + 1 ))
        f=$(list_screens | sed -n "${idx}p")
    fi
    echo "$f"
}

# ---------------------------------------------------------------- device

os_version() {
    v=$(sed -n 's/^REMARKABLE_RELEASE_VERSION=//p' /usr/share/remarkable/update.conf 2>/dev/null | head -n 1)
    [ -n "$v" ] || v=$(sed -n 's/^IMG_VERSION=//p' /etc/os-release 2>/dev/null | tr -d '"' | head -n 1)
    [ -n "$v" ] || v=$(sed -n 's/^VERSION_ID=//p' /etc/os-release 2>/dev/null | tr -d '"' | head -n 1)
    echo "${VERSION_OVERRIDE:-$v}"
}

# The SleepScreenPath setting works on OS 3.2-3.13 and 3.20+; otherwise replace the system image.
pick_method() {
    if [ "$METHOD" != "auto" ]; then echo "$METHOD"; return; fi
    [ "$DEVICE" = paperpro ] && { echo both; return; }
    v=$(os_version); maj=$(echo "$v" | cut -d. -f1); min=$(echo "$v" | cut -d. -f2)
    case "$maj$min" in *[!0-9]*|"") echo usr; return ;; esac
    if [ "$maj" -gt 3 ] || { [ "$maj" -eq 3 ] && { [ "$min" -ge 20 ] || { [ "$min" -ge 2 ] && [ "$min" -le 13 ]; }; }; }; then
        echo conf
    else
        echo usr
    fi
}

detect_device() {
    case "$(cat "$MACHINE_FILE" 2>/dev/null)" in
        *"reMarkable 2"*) echo rm2 ;;
        *Ferrari*)        echo paperpro ;;
        *)                echo unknown ;;
    esac
}
[ -n "$DEVICE" ] || DEVICE=$(detect_device)

# The system drive is read-only on the Paper Pro: unlock it only for the moment we write to it.
root_is_ro() { [ "$DRYRUN" != 1 ] && mount | grep -q ' on / type .*[(,]ro[,)]'; }
with_rw_root() {
    if root_is_ro; then
        mount -o remount,rw / || return 1
        "$@"; rc=$?
        sync; mount -o remount,ro / 2>/dev/null
        return $rc
    fi
    "$@"
}

xochitl_running() { [ "$DRYRUN" = 1 ] && return 1; systemctl is-active --quiet xochitl 2>/dev/null; }

restart_ui() {
    if [ "$DRYRUN" = 1 ]; then log "(dry run) would restart the interface"; return 0; fi
    log "restarting the interface to load the new sleep screen"
    systemctl restart xochitl
}

conf_has_path() { grep -q "^SleepScreenPath=$CURRENT\$" "$XOCHITL_CONF" 2>/dev/null; }

# Write or remove the SleepScreenPath line. Only call while the interface is stopped.
set_conf_path() {
    p=$1
    mkdir -p "$(dirname "$XOCHITL_CONF")"
    [ -f "$XOCHITL_CONF" ] || printf '[General]\n' > "$XOCHITL_CONF"
    [ -f "$SS_HOME/xochitl.conf.orig" ] || cp "$XOCHITL_CONF" "$SS_HOME/xochitl.conf.orig"
    if grep -q '^\[General\]' "$XOCHITL_CONF"; then
        awk -v p="$p" '/^SleepScreenPath=/ {next} {print} /^\[General\]/ && p != "" {print "SleepScreenPath=" p}' \
            "$XOCHITL_CONF" > "$XOCHITL_CONF.tmp" && mv "$XOCHITL_CONF.tmp" "$XOCHITL_CONF"
    elif [ -n "$p" ]; then
        printf '\n[General]\nSleepScreenPath=%s\n' "$p" >> "$XOCHITL_CONF"
    fi
}

write_usr() {                           # copy $1 over the system sleep image
    [ -f "$SS_HOME/suspended.original.png" ] || cp "$USR_SUSPENDED" "$SS_HOME/suspended.original.png" 2>/dev/null
    with_rw_root cp "$1" "$USR_SUSPENDED" || { log "could not write $USR_SUSPENDED"; return 1; }
}

# ---------------------------------------------------------------- commands

cmd_apply() {
    load_state
    restart=1; [ "${1:-}" = "--no-restart" ] && restart=0
    n=$(day_number)
    f=$(screen_for_day "$n") || { log "no screens downloaded yet"; return 1; }
    method=$(pick_method)
    fix_conf=0; fix_usr=0
    case "$method" in conf|both) conf_has_path || fix_conf=1 ;; esac
    case "$method" in usr|both) uses_usr=1 ;; *) uses_usr=0 ;; esac
    [ "$uses_usr" = 1 ] && ! cmp -s "$CURRENT" "$USR_SUSPENDED" 2>/dev/null && fix_usr=1
    if [ "$f" = "$APPLIED" ] && [ -f "$CURRENT" ] && [ "$fix_conf" = 0 ] && [ "$fix_usr" = 0 ]; then
        return 0                        # already showing today's screen
    fi
    cp "$SCREENS/$f" "$CURRENT.tmp" && mv "$CURRENT.tmp" "$CURRENT"
    [ "$uses_usr" = 1 ] && { write_usr "$CURRENT" || return 1; }
    if [ "$fix_conf" = 1 ]; then
        was_running=0; xochitl_running && was_running=1
        [ "$was_running" = 1 ] && systemctl stop xochitl
        set_conf_path "$CURRENT"
        [ "$was_running" = 1 ] && systemctl start xochitl && restart=0
    fi
    APPLIED=$f; save_state
    log "day $n: $f ($method)"
    [ "$restart" = 1 ] && restart_ui
    return 0
}

# Download URL to DEST. The stock reMarkable wget cannot do https, so the installer
# records a working method in FETCH (see install.sh).
fetch() {
    case "${FETCH:-curl}" in
        curl)     curl -fsSL --max-time 90 -o "$2" "$1" ;;
        gnuwget)  "$SS_HOME/bin/wget" -q -T 90 ${CA_FILE:+--ca-certificate="$CA_FILE"} -O "$2" "$1" ;;
        gnuwget-nocheck) "$SS_HOME/bin/wget" -q -T 90 --no-check-certificate -O "$2" "$1" ;;
        wget)     wget -q -T 90 -O "$2" "$1" ;;
    esac
}

cmd_refill() {
    load_state
    force=0; [ "${1:-}" = "--force" ] && force=1
    n=$(day_number); have=$(max_downloaded)
    if [ "$force" = 0 ]; then
        [ $(( have - n )) -lt "$REFILL_DAYS" ] || return 0
        [ $(( $(now) - LAST_REFILL )) -gt 10800 ] || return 0      # at most every 3 hours
    fi
    mkdir "$SS_HOME/.lock" 2>/dev/null || {
        # a refill is already running, unless the lock is stale (older than 30 minutes)
        [ -n "$(find "$SS_HOME/.lock" -maxdepth 0 -mmin +30 2>/dev/null)" ] || return 0
        rmdir "$SS_HOME/.lock"; mkdir "$SS_HOME/.lock" || return 0
    }
    trap 'rm -rf "$SS_HOME/.lock"' EXIT
    LAST_REFILL=$(now); save_state
    tries=0
    until fetch "$REPO_RAW/index.txt" "$SS_HOME/index.txt"; do
        tries=$((tries + 1))
        [ "$tries" -ge 12 ] && { log "refill: no connection to GitHub"; return 1; }
        sleep 10                        # Wi-Fi may still be reconnecting after wake
    done
    got=0
    while read -r id first last; do
        case "$id" in ''|\#*) continue ;; esac
        [ "$last" -gt "$have" ] || continue
        tmp="$SS_HOME/.dl-$id"; rm -rf "$tmp"; mkdir -p "$tmp"
        if ! fetch "$REPO_RAW/batches/$DEVICE/$id/manifest.txt" "$tmp/manifest.txt"; then
            log "refill: could not get $id manifest"; rm -rf "$tmp"; continue
        fi
        ok=1
        while read -r sum file; do
            [ -n "$file" ] || continue
            fetch "$REPO_RAW/batches/$DEVICE/$id/$file" "$tmp/$file" || { ok=0; break; }
        done < "$tmp/manifest.txt"
        if [ "$ok" = 1 ] && (cd "$tmp" && sha256sum -c manifest.txt >/dev/null 2>&1); then
            for f in "$tmp"/*.png; do mv "$f" "$SCREENS/"; done
            got=$((got + 1)); log "refill: added $id (screens $first-$last)"
        else
            log "refill: $id failed to download or verify; will retry later"
        fi
        rm -rf "$tmp"
    done < "$SS_HOME/index.txt"
    [ "$got" -gt 0 ] || log "refill: nothing new on GitHub yet (have up to $have, today is $n)"
    return 0
}

cmd_daemon() {
    log "daemon started"
    last=$(date +%s); last_refill_check=0
    while :; do
        sleep 5
        t=$(date +%s)
        if [ $(( t - last )) -gt 60 ]; then     # wall clock jumped: the tablet just woke up
            cmd_apply
            ( cmd_refill ) &
        fi
        if [ $(( t - last_refill_check )) -gt 21600 ]; then
            last_refill_check=$t
            ( cmd_refill ) &
        fi
        last=$t
    done
}

cmd_show() {
    f=$(list_screens | grep "^$(printf '%03d' "$1")-" | head -n 1)
    [ -n "$f" ] || { echo "screen $1 is not downloaded"; return 1; }
    cp "$SCREENS/$f" "$CURRENT"
    case "$(pick_method)" in usr|both) write_usr "$CURRENT" ;; esac
    APPLIED=$f; save_state; log "showing $f on request"; restart_ui
}

cmd_status() {
    n=$(day_number); have=$(max_downloaded)
    echo "reMarkable OS:   $(os_version) on $DEVICE  (method: $(pick_method))"
    echo "Day:             $n  ->  $(screen_for_day "$n" 2>/dev/null || echo none)"
    echo "Showing:         ${APPLIED:-nothing yet}"
    echo "Downloaded:      $(list_screens | wc -l) screens, up to no. $have ($(( have - n )) days left)"
    echo "Source:          $REPO_RAW"
    svc=$(systemctl is-enabled sleepscreens.service 2>/dev/null) || svc="not installed"
    echo "Services:        $svc"
    echo "Recent log:"; tail -n 5 "$LOG" 2>/dev/null | sed 's/^/  /'
}

cmd_uninstall() {
    for u in sleepscreens.service sleepscreens-boot.service; do
        systemctl stop "$u" 2>/dev/null
        with_rw_root rm -f "$SYSTEMD_DIR/$u" "$SYSTEMD_DIR/multi-user.target.wants/$u" \
            "/etc/systemd/system/$u" "/etc/systemd/system/multi-user.target.wants/$u"
    done
    systemctl daemon-reload 2>/dev/null
    was_running=0; xochitl_running && was_running=1
    [ "$was_running" = 1 ] && systemctl stop xochitl
    set_conf_path ""
    [ -f "$SS_HOME/suspended.original.png" ] && write_usr "$SS_HOME/suspended.original.png"
    [ "$was_running" = 1 ] && systemctl start xochitl
    log "uninstalled"
    if [ "${1:-}" = "--purge" ]; then rm -rf "$SS_HOME"; echo "Removed $SS_HOME"; fi
    echo "Sleep screen restored to the reMarkable default."
}

case "${1:-status}" in
    apply)     shift; cmd_apply "$@" ;;
    refill)    shift; cmd_refill "$@" ;;
    daemon)    cmd_daemon ;;
    show)      cmd_show "${2:?screen number}" ;;
    status)    cmd_status ;;
    uninstall) shift; cmd_uninstall "$@" ;;
    method)    sed -i '/^METHOD=/d' "$SS_HOME/config"; echo "METHOD=${2:?conf|usr|both}" >> "$SS_HOME/config"
               APPLIED=""; save_state; METHOD=$2; cmd_apply ;;
    fetchtest) t=$(mktemp); fetch "${2:?url}" "$t" 2>/dev/null && [ -s "$t" ]; rc=$?; rm -f "$t"; exit $rc ;;
    *) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
