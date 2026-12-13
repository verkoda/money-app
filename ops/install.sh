#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
uuid=$1
port=8443
test -b "/dev/disk/by-uuid/$uuid"
python3 -c 'import openpyxl' 2>/dev/null || apt-get install -y --no-install-recommends python3-openpyxl
python3 -c 'import cryptography,google.auth,requests,reportlab,openpyxl'
id reserve >/dev/null 2>&1 || useradd -r -M -s /usr/sbin/nologin reserve
install -d -m700 -o reserve -g reserve /var/lib/reserve
install -d -m700 /etc/reserve
install -d /opt/reserve/releases /usr/local/lib/reserve
install -m644 *.service *.timer *.socket /etc/systemd/system/
install -m644 backup.py deploy.py RECOVERY.md /usr/local/lib/reserve/
if ! test -f /etc/reserve/backup.key; then
 test "$(stat -c%s backup.key)" = 32
 install -m600 backup.key /etc/reserve/
fi
echo "$uuid" > /etc/reserve/uuid
echo "$uuid" > /opt/reserve/uuid
tailscale status --json | python3 -c 'import sys,json;s=json.load(sys.stdin);print("OWNER="+s["User"][str(s["Self"]["UserID"])]["LoginName"]);print("HOST="+s["Self"]["DNSName"].rstrip(".")+":8443")' >/etc/reserve/server.env
chmod 600 /etc/reserve/server.env
if ! test -d /opt/reserve/repository.git; then
 git init --bare -q /opt/reserve/repository.git
 git --git-dir=/opt/reserve/repository.git remote add origin https://github.com/verkoda/money-app.git
 chmod 700 /opt/reserve/repository.git
fi
if ! test -f /etc/reserve/github; then ssh-keygen -q -t ed25519 -N '' -C reserve-read -f /etc/reserve/github; fi
# Stop the interim manager before handing over the single live ledger.
base=$(dirname "$PWD")/reserve
if test -d "$base/repository.git"; then
 uid_owner=$(stat -c %u "$base")
 runuser -u "$SUDO_USER" -- env XDG_RUNTIME_DIR="/run/user/$uid_owner" systemctl --user disable --now reserve-mount.service reserve-deploy.timer reserve-backup.timer reserve.service
 runuser -u "$SUDO_USER" -- env XDG_RUNTIME_DIR="/run/user/$uid_owner" systemctl --user stop reserve-deploy.service reserve-backup.service
 if test -f "$base/data/reserve.db" && ! test -f /var/lib/reserve/reserve.db; then
   runuser -u "$SUDO_USER" -- python3 -I -c 'import sys,sqlite3;src=sqlite3.connect(sys.argv[1]+"/data/reserve.db");dest=sqlite3.connect(sys.argv[1]+"/handover.sqlite");src.backup(dest);assert dest.execute("pragma integrity_check").fetchall()==[("ok",)]' "$base"
   install -o reserve -g reserve -m600 "$base/handover.sqlite" /var/lib/reserve/reserve.db
 fi
fi
install -d -m700 /mnt/household
line="UUID=$uuid /mnt/household vfat rw,nosuid,nodev,noexec,umask=0077,nofail,x-systemd.device-timeout=4s 0 0"
if ! grep -Fqx "$line" /etc/fstab; then
 ! grep -qE "$uuid|/mnt/household" /etc/fstab || exit 1
 printf '\n%s\n' "$line" >> /etc/fstab
fi
systemctl daemon-reload
dest=$(findmnt -rn -S "UUID=$uuid" -o TARGET || true)
if test "$dest" != /mnt/household; then
 if test -n "$dest"; then umount "$dest"; fi
 mount /mnt/household
fi
findmnt /mnt/household
tailscale serve --bg --yes --https=$port http://127.0.0.1:8775
systemctl enable reserve.service reserve-link.service
systemctl enable --now reserve-import.socket reserve-deploy.timer reserve-backup.timer
systemctl start reserve-deploy.service
if systemctl is-active --quiet reserve.service; then systemctl start reserve-backup.service; fi
rm -f backup.key
tailscale serve status
