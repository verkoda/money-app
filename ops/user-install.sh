#!/bin/bash
# Temporary user-manager installation for a Pi awaiting system administration.
set -eu
umask 077
base="$HOME/.local/share/reserve"
units="$HOME/.config/systemd/user"
test ! -d /opt/reserve
mkdir -p "$base"/{config,releases,data,ops} "$units"
cd "$base"
cp ../reserve-install/{backup.py,deploy.py,RECOVERY.md} ops/
test -f config/backup.key || cp ../reserve-install/backup.key config/
echo "$1" > uuid
cp uuid config/
test -b "/dev/disk/by-uuid/$1"
tailscale status --json | python3 -c 'import sys,json;s=json.load(sys.stdin);print("OWNER="+s["User"][str(s["Self"]["UserID"])]["LoginName"]);print("HOST="+s["Self"]["DNSName"].rstrip(".")+":8443")' > config/server.env
cat >>config/server.env <<EOF
PYTHONPATH=$base/deps
RESERVE_DATA=$base/data
RESERVE_STATE=$base
RESERVE_MOUNT=$2
EOF
if ! test -d repository.git; then
 git init --bare -q repository.git
 git --git-dir=repository.git remote add origin https://github.com/verkoda/money-app.git
fi
if ! test -f config/github; then ssh-keygen -q -t ed25519 -N '' -C reserve-read -f config/github; fi
for job in deploy backup; do
 cat "../reserve-install/reserve-$job.timer" > "$units/reserve-$job.timer"
 cat > "$units/reserve-$job.service" <<EOF
[Unit]
ConditionPathExists=!/opt/reserve/current
[Service]
Type=oneshot
EnvironmentFile=$base/config/server.env
ExecStart=/usr/bin/python3 -B $base/ops/$job.py nightly
Nice=12
TimeoutStartSec=500
UMask=0077
NoNewPrivileges=yes
StandardOutput=append:$base/$job.log
StandardError=append:$base/$job.log
EOF
done
cat > "$units/reserve.service" <<EOF
[Unit]
ConditionPathExists=!/opt/reserve/current
[Service]
EnvironmentFile=$base/config/server.env
WorkingDirectory=$base/current
ExecStart=/usr/bin/python3 -B server.py
UMask=0077
NoNewPrivileges=yes
Restart=on-failure
RestartSec=5s
MemoryMax=240M
[Install]
WantedBy=default.target
EOF
cat > "$units/reserve-mount.service" <<EOF
[Unit]
ConditionPathExists=!/opt/reserve/current
[Service]
Type=oneshot
EnvironmentFile=$base/config/server.env
ExecStart=/usr/bin/python3 -B $base/ops/backup.py mount
TimeoutStartSec=25
[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
loginctl --no-ask-password enable-linger "$(id -un)"
systemctl --user enable --now reserve-mount.service || echo "USB unavailable. Backups will retry at the next scheduled run."
systemctl --user enable reserve.service
systemctl --user enable --now reserve-deploy.timer reserve-backup.timer
tailscale serve --bg --yes --https=8443 http://127.0.0.1:8775
