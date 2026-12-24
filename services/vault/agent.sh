#!/bin/sh
# Write the files of the services with Vault Agent: /run/services/<service>/<SECRET>. Each of these
# folders is a volume in memory, and a service mounts only its own.
set -eu

config=/tmp/agent.hcl

template() { # service, file, where the content comes from
    owner=$(awk -v name="$1" '$1 == "service" && $2 == name { print $3 }' /vault/ft/secrets.conf)
    cat <<END
template {
  $3
  destination          = "/run/services/$1/$2"
  perms                = "0400"
  user                 = "$owner"
  error_on_missing_key = true
}
END
}

{
    cat <<END
vault {
  address = "$VAULT_ADDR"
}

auto_auth {
  method "approle" {
    config = {
      role_id_file_path                   = "/vault/agent/agent-role-id"
      secret_id_file_path                 = "/vault/agent/agent-secret-id"
      remove_secret_id_file_after_reading = false
    }
  }
}

template_config {
  exit_on_retry_failure = true
}
END
    awk '$1 == "secret" { for (i = 4; i <= NF; i++) print $i, $2 }' /vault/ft/secrets.conf |
        while read -r service name; do
            template "$service" "$name" \
                "contents = \"{{ with secret \\\"secret/data/ft_transcendence/$name\\\" }}{{ .Data.data.value }}{{ end }}\""
        done
    template prometheus web.yml 'source = "/vault/ft/prometheus-web.yml.ctmpl"'
} >"$config"

exec vault agent -config="$config"
