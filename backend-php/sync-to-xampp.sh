#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ $# -ge 1 ]]; then
  XAMPP_ROOT="$1"
elif [[ -d "/opt/lampp/htdocs" ]]; then
  XAMPP_ROOT="/opt/lampp"
elif [[ -d "/Applications/XAMPP/xamppfiles/htdocs" ]]; then
  XAMPP_ROOT="/Applications/XAMPP/xamppfiles"
else
  echo "Khong tim thay thu muc XAMPP mac dinh (/opt/lampp hoac /Applications/XAMPP/xamppfiles)." >&2
  echo "Cach dung: ./backend-php/sync-to-xampp.sh <duong-dan-xampp>" >&2
  exit 1
fi

HTDOCS_DIR="${XAMPP_ROOT}/htdocs"
TARGET_DIR="${HTDOCS_DIR}/ifbbpro-api"

if [[ ! -d "${HTDOCS_DIR}" ]]; then
  echo "Khong tim thay thu muc htdocs tai ${HTDOCS_DIR}." >&2
  exit 1
fi

mkdir -p "${TARGET_DIR}"

for item in "${SCRIPT_DIR}"/* "${SCRIPT_DIR}"/.htaccess; do
  name="$(basename "${item}")"
  if [[ ! -e "${item}" ]]; then
    continue
  fi
  if [[ "${name}" == "sync-to-xampp.ps1" || "${name}" == "sync-to-xampp.sh" || "${name}" == "README.md" ]]; then
    continue
  fi
  cp -R "${item}" "${TARGET_DIR}/"
done

echo "Da dong bo backend-php -> ${TARGET_DIR}"
echo "API Health URL: http://localhost/ifbbpro-api/health"
