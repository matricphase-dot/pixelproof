#!/bin/bash
# Reproduce the real-model results shipped in the report (CPU only, ~2 h on 2 cores, ~1 GB RAM).
cd "$(dirname "$0")/.."
export MPLCONFIGDIR=/tmp/mpl
while pgrep -f "model local:smolvlm-256m --workers 1" >/dev/null; do sleep 20; done
echo "== SmolVLM-256M on benchmark";  python3 -m pixelproof eval --bench bench  --model local:smolvlm-256m --workers 1 2>&1 | grep -v PyTorch
echo "== SmolVLM-256M on probes";     python3 -m pixelproof eval --bench probes --model local:smolvlm-256m --workers 1 2>&1 | grep -v PyTorch
echo "== SmolVLM-500M on benchmark (stratified 300)"; python3 -m pixelproof eval --bench bench --model local:smolvlm-500m --workers 1 --limit 300 2>&1 | grep -v PyTorch
echo "== DONE"
