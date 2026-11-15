#!/bin/sh
# Container entrypoint. Starts as root only to fix the ownership of the mounted volumes (older
# deployments created them root-owned), then runs the command as the unprivileged "app" user.
set -e
if [ "$(id -u)" = "0" ]; then
    for dir in /app/media /app/backups /app/data /app/staticfiles; do
        if [ -d "$dir" ] && [ "$(stat -c %u "$dir")" != "10001" ]; then
            chown -R 10001:10001 "$dir"
        fi
    done
    exec setpriv --reuid=10001 --regid=10001 --init-groups "$@"
fi
exec "$@"
