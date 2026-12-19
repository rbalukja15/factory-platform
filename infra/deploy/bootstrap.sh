#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 server for the app (M0-5). Run as root:
#
#   ./bootstrap.sh "<the deploy user's SSH public key>"
#
# Installs Docker, makes a non-root `deploy` user that can log in only with that key, turns the
# firewall on for SSH, HTTP and HTTPS only, switches off password and root SSH login, and
# turns on automatic security updates. Safe to run again. BOOTSTRAP_DRY_RUN=1 only prints.
set -euo pipefail

die() { echo "bootstrap: $*" >&2; exit 1; }
run() {
  if [ -n "${BOOTSTRAP_DRY_RUN:-}" ]; then echo "+ $*"; else "$@"; fi
}

pubkey="${1:-}"
[[ "$pubkey" =~ ^(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp[0-9]+)\ [A-Za-z0-9+/=]+(\ .*)?$ ]] \
  || die "usage: $0 \"<ssh public key>\" (the line from your id_ed25519.pub)"
[ -n "${BOOTSTRAP_DRY_RUN:-}" ] || [ "$(id -u)" -eq 0 ] || die "run as root"
user="${DEPLOY_USER:-deploy}"
app_dir="${APP_DIR:-/srv/factory}"

export DEBIAN_FRONTEND=noninteractive
run apt-get update -qq
run apt-get install -y -qq docker.io docker-compose-v2 ufw fail2ban unattended-upgrades

id "$user" >/dev/null 2>&1 || run useradd --create-home --shell /bin/bash "$user"
# The docker group can start containers as root: the deploy user is trusted with this server.
run usermod -aG docker "$user"
run install -d -m 700 -o "$user" -g "$user" "/home/$user/.ssh"
if [ -n "${BOOTSTRAP_DRY_RUN:-}" ]; then
  echo "+ add the key to /home/$user/.ssh/authorized_keys (once)"
else
  touch "/home/$user/.ssh/authorized_keys"
  grep -qxF "$pubkey" "/home/$user/.ssh/authorized_keys" || echo "$pubkey" >>"/home/$user/.ssh/authorized_keys"
  chown "$user:$user" "/home/$user/.ssh/authorized_keys"
  chmod 600 "/home/$user/.ssh/authorized_keys"
fi
run install -d -m 755 -o "$user" -g "$user" "$app_dir" "$app_dir/infra"

# Firewall. Docker publishes ports around ufw, so only Caddy may publish any (it does: 80 and 443).
run ufw default deny incoming
run ufw default allow outgoing
run ufw allow 22/tcp
run ufw allow 80/tcp
run ufw allow 443/tcp
run ufw allow 443/udp
run ufw --force enable

# SSH: keys only, no root. Checked before it is applied, so a typo cannot lock you out.
if [ -n "${BOOTSTRAP_DRY_RUN:-}" ]; then
  echo "+ write /etc/ssh/sshd_config.d/10-factory.conf (no passwords, no root login) and reload sshd"
else
  cat >/etc/ssh/sshd_config.d/10-factory.conf <<'CONF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
CONF
  sshd -t || { rm -f /etc/ssh/sshd_config.d/10-factory.conf; die "sshd rejected the config; removed it"; }
  systemctl reload ssh
fi

run systemctl enable --now fail2ban unattended-upgrades

cat <<MSG
bootstrap: done. Before you close this session, open a second terminal and check that
  ssh $user@<this server>
works. Then follow docs/deploy.md (DNS, infra/.env, registry login, GitHub setup).
MSG
