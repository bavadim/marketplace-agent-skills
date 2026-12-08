#!/bin/bash
# Usage: bash python.sh PYTHON SCRIPT [ARGS...]. Run in the current process group.
set -euo pipefail

if (( $# == 0 )); then
    echo 'Python command required' >&2
    exit 64
fi

export _SKILL_PYTHON_LAUNCH_PID=$$
exec "$@"
