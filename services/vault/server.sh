#!/bin/sh
# Start Vault, and unseal it when the setup has left the key. Without the key file Vault stays sealed
# until somebody unseals it by hand.
key=/vault/keys/unseal-key

umask 007
rm -f /vault/socket/vault.sock
vault server -config=/vault/config/server.hcl &
server=$!
trap 'kill -TERM $server' TERM INT

if [ -s "$key" ]; then
    # Exit code 2 means that Vault answers and is sealed, and 1 that it doesn't answer yet
    vault status >/dev/null 2>&1
    while [ $? = 1 ] && kill -0 $server; do
        sleep 1
        vault status >/dev/null 2>&1
    done
    vault write sys/unseal key=@"$key" >/dev/null && echo "Vault is unsealed"
fi

wait $server
# A signal ends the first wait before Vault has closed its files
wait $server
