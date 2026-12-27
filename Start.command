#!/bin/bash
export PATH="/opt/local/bin:/opt/local/sbin:$PATH"
cd "$(dirname "$0")"
if [ -x /opt/homebrew/bin/python3 ]; then P=/opt/homebrew/bin/python3; elif [ -x /usr/local/bin/python3 ]; then P=/usr/local/bin/python3; else P=python3; fi
"$P" app.py
read -p 'Press Enter to close...'
