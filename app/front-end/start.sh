#!/bin/sh
# Start the server of the Docker setup with the secrets that Vault hands to it, one file for each.
# An empty secret is left out, so that a value in app/front-end/.env still counts.
for file in /run/secrets/[A-Z]*; do
  [ -s "$file" ] && export "$(basename "$file")=$(cat "$file")"
done
[ -e "$file" ] || { echo "Vault has not written the secrets yet" && exit 1; }
exec npm run start
