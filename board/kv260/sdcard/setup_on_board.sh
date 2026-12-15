#!/usr/bin/env bash
# Run after the stock Ubuntu first boot and network setup, on the KV260 itself.
set -euo pipefail
if [[ $EUID -ne 0 ]]; then
  echo "Run with sudo bash setup_on_board.sh" >&2
  exit 1
fi
source /etc/os-release
if [[ ${ID:-} != ubuntu || ${VERSION_ID:-} != 22.04 || $(uname -m) != aarch64 ]]; then
  echo "This setup requires Ubuntu 22.04 on the KV260 (aarch64)." >&2
  exit 1
fi
payload_dir="$(cd "$(dirname "$0")" && pwd)"
python3 "$payload_dir/run_on_board.py" --verify-only
install -d /opt/eat-fpga
cp -R "$payload_dir/." /opt/eat-fpga/
if ! /usr/local/share/pynq-venv/bin/python3 -c 'import pynq' 2>/dev/null; then
  apt-get update
  apt-get install -y git wget ca-certificates
  if [[ ! -d /opt/Kria-PYNQ/.git ]]; then
    git clone https://github.com/Xilinx/Kria-PYNQ.git /opt/Kria-PYNQ
  fi
  git -C /opt/Kria-PYNQ checkout --detach 8b975f43706490d179002900ff281480f7799ca5
  (cd /opt/Kria-PYNQ && env LOGNAME=root bash install.sh -b KV260)
fi
cat > /usr/local/bin/eat-fpga-smoke <<'RUN'
#!/usr/bin/env bash
set -euo pipefail
source /etc/profile.d/pynq_venv.sh
exec /usr/local/share/pynq-venv/bin/python3 /opt/eat-fpga/run_on_board.py "$@"
RUN
chmod 755 /usr/local/bin/eat-fpga-smoke
/usr/local/share/pynq-venv/bin/python3 /opt/eat-fpga/run_on_board.py --verify-only
echo "Setup complete. Unload any stock application with sudo xmutil unloadapp if one is active."
echo "Then run: sudo eat-fpga-smoke"
echo "For all six frozen model cases: sudo eat-fpga-smoke --all"
