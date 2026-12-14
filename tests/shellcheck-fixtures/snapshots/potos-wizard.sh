#!/usr/bin/env bash
# Ansible managed
# Runs an installed potos wizard: potos-wizard.sh <name>
set -euo pipefail

NAME="${1:-}"
WIZARDS_DIR="/var/lib/potos/wizards"
LOCK="/var/lock/potos.lock"
VENV="/var/lib/potos/virtenv"
LOG_DIR="/var/log/potos"
CLIENT_NAME="potos"

die() {
  echo "ERROR: $*" >&2
  exit 1
}

[[ "${NAME}" =~ ^[a-z0-9-]+$ ]] || die "usage: $0 <wizard-name> (lowercase letters, digits, dashes)"

# The polkit action for this launcher carries allow_gui, so pkexec keeps
# DISPLAY/XAUTHORITY and argv[1] stays the wizard name for the argv1 match.
if [ "${EUID}" -ne 0 ]; then
  exec pkexec --disable-internal-agent "$0" "${NAME}"
fi

DEFINITION="${WIZARDS_DIR}/${NAME}.yml"
[ -f "${DEFINITION}" ] || die "no wizard definition at ${DEFINITION}"

export ANSIBLE_COLLECTIONS_PATH="/var/lib/potos/galaxy/collections:/usr/share/ansible/collections"
export LANG="${LANG:-C.UTF-8}"
export LC_ALL="${LC_ALL:-C.UTF-8}"

LOG="${LOG_DIR}/wizard-${NAME}.log"
mkdir -p "${LOG_DIR}"

dialog() {
  local body="$1" image=""
  [ -f "/usr/share/potos/logo.png" ] && image="image=/usr/share/potos/logo.png image_on_top=true"
  "${VENV}/bin/ansible" localhost -i localhost, -c local \
    -m projectpotos.base.yad \
    -a "dialog=message title='${CLIENT_NAME} wizard' align=center borders=20 ${image} text='${body}'" \
    >>"${LOG}" 2>&1 || true
}

[ -f "${LOCK}" ] || touch "${LOCK}"
exec {flockfd}<"${LOCK}"
if ! flock -n "${flockfd}"; then
  dialog "${CLIENT_NAME} is currently applying updates. Please try again in a few minutes."
  exit 0
fi

RC=0
"${VENV}/bin/ansible-playbook" -i localhost, -c local \
  -e "wizard_name=${NAME}" \
  projectpotos.base.wizard 2>&1 | tee -a "${LOG}" || RC=$?

if [ "${RC}" -ne 0 ]; then
  dialog "Attention: the ${CLIENT_NAME} wizard '${NAME}' failed.
See ${LOG} for details."
  exit "${RC}"
fi
exit 0
