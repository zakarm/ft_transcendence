#!/bin/sh
# Prepare Vault. Runs before every start of the stack, and does only what is missing:
#   1. create and unseal Vault, and give the setup and the agent their own limited sign-in
#   2. move the secrets that are written in .env into Vault
#   3. create the secrets that still have no value
#
# With arguments it manages secrets, see the Makefile:
#   setup.sh list | get NAME | set NAME (reads the value from standard input)
set -eu

config=/vault/ft/secrets.conf
keys=/vault/keys
agent=/vault/agent
env_file=/project/.env
base=secret/ft_transcendence
work=/dev/shm/setup

umask 077
mkdir -p "$work"
trap 'rm -rf "$work"' EXIT
# The token helper would write the token to the home folder
export HOME="$work"

fail() {
    echo "Vault setup: $*" >&2
    exit 1
}

names() {
    awk '$1 == "secret" { print $2 }' "$config"
}

field() { # name, column
    awk -v name="$1" -v column="$2" '$1 == "secret" && $2 == name { print $column }' "$config"
}

wait_for_vault() {
    for _ in $(seq 60); do
        code=0
        vault status >"$work/status" 2>/dev/null || code=$?
        [ $code = 1 ] || return 0
        sleep 1
    done
    fail "Vault does not answer"
}

create() {
    echo "Creating Vault"
    vault operator init -key-shares=1 -key-threshold=1 >"$work/init"
    awk '/^Unseal Key 1:/ { printf "%s", $NF }' "$work/init" >"$keys/unseal-key"
    # Kept until the setup below is complete, so that an interrupted first start can continue
    awk '/^Initial Root Token:/ { printf "%s", $NF }' "$work/init" >"$keys/root-token"
    chown vault "$keys/unseal-key"
}

unseal() {
    [ -s "$keys/unseal-key" ] || fail "Vault is sealed. Unseal it with: docker exec -it vault vault operator unseal"
    vault write sys/unseal key=@"$keys/unseal-key" >/dev/null
    # The only server of a cluster still elects itself. Until it is active, it refuses every request.
    for _ in $(seq 60); do
        vault status >"$work/status" 2>/dev/null && grep -Eq '^HA Mode +active' "$work/status" && return 0
        sleep 1
    done
    fail "Vault did not become ready"
}

configure() {
    echo "Setting the rights of the setup and the agent"
    VAULT_TOKEN=$(cat "$keys/root-token")
    export VAULT_TOKEN
    vault audit list 2>/dev/null | grep -q '^file/' || vault audit enable file file_path=stdout
    vault secrets list | grep -q '^secret/' || vault secrets enable -path=secret -version=2 kv
    vault auth list | grep -q '^approle/' || vault auth enable approle
    for role in setup agent; do
        vault policy write "$role" "/vault/ft/$role.hcl"
        vault write "auth/approle/role/$role" token_policies="$role" token_ttl=1h token_max_ttl=24h
    done
    save_login setup "$keys"
    vault token revoke -self
    rm "$keys/root-token"
    unset VAULT_TOKEN
}

save_login() { # role, folder
    vault read -field=role_id "auth/approle/role/$1/role-id" >"$2/$1-role-id"
    vault write -f -field=secret_id "auth/approle/role/$1/secret-id" >"$2/$1-secret-id"
}

sign_in() {
    VAULT_TOKEN=$(vault write -field=token auth/approle/login \
        role_id=@"$keys/setup-role-id" secret_id=@"$keys/setup-secret-id")
    export VAULT_TOKEN
}

has() {
    vault kv get "$base/$1" >/dev/null 2>&1
}

get() {
    vault kv get -field=value "$base/$1" 2>/dev/null
}

save() { # name, value from standard input
    cat >"$work/value"
    vault kv put "$base/$1" value=@"$work/value" >/dev/null
    rm "$work/value"
}

random() {
    # A letter first: some programs read a password of digits as a number
    printf 'p%s' "$(head -c 512 /dev/urandom | tr -dc 'A-Za-z0-9' | head -c 47)"
}

wallet() {
    printf '0x%s' "$(head -c 32 /dev/urandom | od -An -v -tx1 | tr -d ' \n')"
}

# The value of a line in .env, read as Docker Compose reads it
from_env() {
    line=$(grep -E "^[[:space:]]*(export[[:space:]]+)?$1[[:space:]]*=" "$env_file" | tail -n 1 | tr -d '\r') || return 0
    value=$(printf %s "${line#*=}" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
    case $value in
        \'*) value=${value#\'}; printf %s "${value%%\'*}" ;;
        \"*) value=${value#\"}; printf %s "${value%%\"*}" | sed 's/\$\$/$/g' ;;
        \#*) ;;
        *) printf %s "$value" | sed 's/[[:space:]]#.*$//; s/[[:space:]]*$//; s/\$\$/$/g' ;;
    esac
}

import() {
    [ -f "$env_file" ] || return 0
    moved=
    for name in $(names); do
        value=$(from_env "$name")
        [ -n "$value" ] || continue
        if has "$name" && [ "$(field "$name" 3)" = random-once ] && [ "$(get "$name")" != "$value" ]; then
            echo "$name in .env is ignored: this password was already set at the first start"
            continue
        fi
        printf %s "$value" | save "$name"
        moved="$moved $name"
    done
    # Contained the database password, and is no longer used
    [ -z "$(from_env DATA_SOURCE_NAME)" ] || moved="$moved DATA_SOURCE_NAME"
    [ -n "$moved" ] || return 0

    # Every value is in Vault now. Write into the same file, because a mounted file can't be replaced.
    cp "$env_file" "$work/env"
    for name in $moved; do
        sed -i -E "s/^([[:space:]]*(export[[:space:]]+)?$name[[:space:]]*=).*/\1/" "$work/env"
    done
    cat "$work/env" >"$env_file"
    echo "Moved from .env to Vault:$moved"
}

fill() {
    for name in $(names); do
        has "$name" && continue
        case $(field "$name" 3) in
            random*) random | save "$name"; echo "Created $name" ;;
            wallet) wallet | save "$name"; echo "Created $name" ;;
            *) printf '' | save "$name" ;;
        esac
    done
}

known() {
    [ -n "$(field "$1" 2)" ] || fail "there is no secret named '$1'. The names are in services/vault/secrets.conf"
}

wait_for_vault
grep -Eq '^Initialized +true' "$work/status" || { create; wait_for_vault; }
grep -Eq '^Sealed +false' "$work/status" || unseal
[ ! -s "$keys/root-token" ] || configure
sign_in

case ${1:-} in
    '')
        import
        fill
        [ -s "$agent/agent-secret-id" ] || save_login agent "$agent"
        echo "The secrets are ready"
        ;;
    list)
        for name in $(names); do
            state=set
            [ -n "$(get "$name")" ] || state=empty
            printf '%-28s %-6s %s\n' "$name" "$state" "$(field "$name" 0 | tr -s " " | cut -d" " -f4-)"
        done
        ;;
    get)
        known "$2"
        get "$2"
        echo
        ;;
    set)
        known "$2"
        [ "$(field "$2" 3)" != random-once ] || ! has "$2" ||
            fail "$2 was stored by its program at the first start, so it can't be changed here"
        tr -d '\r\n' | save "$2"
        echo "Saved $2. Run 'make restart' to use it."
        ;;
    *)
        fail "unknown command '$1'"
        ;;
esac
