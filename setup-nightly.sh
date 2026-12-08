#!/bin/sh
# À lancer avec: sudo sh setup-nightly.sh  -> mises à jour auto à 03:00 (reboot auto désactivé)
set -e
apt-get install -y unattended-upgrades
mkdir -p /etc/systemd/system/apt-daily-upgrade.timer.d
printf '[Timer]\nOnCalendar=\nOnCalendar=*-*-* 03:00\nRandomizedDelaySec=0\n' > /etc/systemd/system/apt-daily-upgrade.timer.d/night.conf
printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > /etc/apt/apt.conf.d/20auto-upgrades
systemctl daemon-reload && systemctl restart apt-daily-upgrade.timer
systemctl list-timers apt-daily-upgrade.timer --no-pager

# --- boutons du dashboard: helper root minimal + sudoers limité à ce seul script
cat > /usr/local/sbin/pcw-upgrade <<'H'
#!/bin/sh
set -e
case "$1" in
  now)   systemd-run --unit=pcw-upgrade /bin/sh -c "apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get -y upgrade" ;;
  later) echo "$2" | grep -Eq '^([01][0-9]|2[0-3]):[0-5][0-9]$' || { echo "heure invalide" >&2; exit 1; }
         systemctl stop pcw-later.timer 2>/dev/null || true
         DAY=today; [ "$(date -d "$2" +%s)" -le "$(date +%s)" ] && DAY=tomorrow  # une seule fois, pas chaque jour
         systemd-run --unit=pcw-later --on-calendar="$(date -d "$DAY $2" '+%F %T')" --service-type=oneshot \
           /bin/sh -c "apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get -y upgrade" ;;
  *) exit 1 ;;
esac
H
chmod 755 /usr/local/sbin/pcw-upgrade
echo "$SUDO_USER ALL=(root) NOPASSWD: /usr/local/sbin/pcw-upgrade" > /etc/sudoers.d/pcw-upgrade
chmod 440 /etc/sudoers.d/pcw-upgrade && visudo -cf /etc/sudoers.d/pcw-upgrade
