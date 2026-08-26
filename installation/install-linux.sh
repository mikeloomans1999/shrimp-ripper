#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
project_dir="$(cd -- "${script_dir}/.." && pwd)"
executable="${1:-${project_dir}/dist/ShrimpRipper/ShrimpRipper}"

if [[ ! -x "${executable}" ]]; then
    echo "Shrimp Ripper executable not found or not executable: ${executable}" >&2
    echo "Build it first, or pass the executable path as the first argument." >&2
    exit 1
fi

executable="$(realpath "${executable}")"
applications_dir="${XDG_DATA_HOME:-${HOME}/.local/share}/applications"
icons_dir="${XDG_DATA_HOME:-${HOME}/.local/share}/icons/hicolor/scalable/apps"
desktop_file="${applications_dir}/shrimp-ripper.desktop"
installed_icon="${icons_dir}/shrimp-ripper.svg"

mkdir -p "${applications_dir}" "${icons_dir}"
install -m 0644 "${project_dir}/shrimp_ripper/gui/icon.svg" \
    "${installed_icon}"

# Also install 512x512 png as a fallback
png_icons_dir="${XDG_DATA_HOME:-${HOME}/.local/share}/icons/hicolor/512x512/apps"
mkdir -p "${png_icons_dir}"
install -m 0644 "${project_dir}/shrimp_ripper/gui/icon-512.png" \
    "${png_icons_dir}/shrimp-ripper.png"

escaped_executable="${executable//\\/\\\\}"
escaped_executable="${escaped_executable//\"/\\\"}"
cat > "${desktop_file}" <<EOF
[Desktop Entry]
Type=Application
Name=Shrimp Ripper
Comment=Posture monitoring and health reminders
Exec="${escaped_executable}"
Icon=shrimp-ripper
Terminal=false
Categories=Utility;
StartupNotify=true
StartupWMClass=ShrimpRipper
EOF
chmod 0644 "${desktop_file}"

command -v update-desktop-database >/dev/null 2>&1 \
    && update-desktop-database "${applications_dir}" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 \
    && gtk-update-icon-cache -f -t "${XDG_DATA_HOME:-${HOME}/.local/share}/icons/hicolor" >/dev/null 2>&1 || true

echo "Installed the Shrimp Ripper Linux launcher."
echo "Open Shrimp Ripper from your application menu so the desktop can match its icon."
