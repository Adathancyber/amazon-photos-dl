#!/usr/bin/env bash
# Clean install of amazon-photos-dl into a private virtualenv (macOS / Linux).
set -euo pipefail
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "python3 is required (macOS: run 'xcode-select --install')"; exit 1; }
[[ "$(uname)" == "Darwin" ]] && xattr -dr com.apple.quarantine . 2>/dev/null || true
echo "Creating a fresh Python environment…"
rm -rf .venv
python3 -m venv .venv
./.venv/bin/pip install --upgrade pip -q
./.venv/bin/pip install -r requirements.txt -q
echo "Installing the Chromium browser used for sign-in…"
./.venv/bin/python -m playwright install chromium
if [[ "$(uname)" == "Linux" ]]; then
  echo "If Chromium fails to start, run: sudo ./.venv/bin/python -m playwright install-deps chromium"
fi
cat > amazon-photos-dl <<'SH'
#!/usr/bin/env bash
DIR="$(cd "$(dirname "$0")" && pwd)"
exec "$DIR/.venv/bin/python" "$DIR/amazon_photos_dl.py" "$@"
SH
chmod +x amazon-photos-dl amazon_photos_dl.py
echo
echo "Installed. Run it from this folder with:"
echo "  ./amazon-photos-dl -u you@example.com --dry-run"
