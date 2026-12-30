#!/usr/bin/env bash
# Starts the API server and the web app. If one of them ends, both end.
cd "$(dirname "$0")" || exit 1

python=backend/.venv/bin/python
[ -x "$python" ] || python=python3

stop() {
	kill $(jobs -p) 2>/dev/null
	wait
}
trap stop EXIT
trap exit INT TERM

"$python" backend/main.py &
node --env-file-if-exists=.env server.js &
wait -n
