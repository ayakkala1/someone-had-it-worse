#!/bin/sh
# usage: require.sh <command> "<install hint>"
if ! command -v "$1" >/dev/null 2>&1; then
  echo "✖ $1 is required for this hook. Install it: $2" >&2
  exit 1
fi
