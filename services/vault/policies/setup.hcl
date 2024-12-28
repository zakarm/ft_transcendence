# The setup adds secrets and creates the sign-in of the agent. It can't change its own rights.
path "secret/data/ft_transcendence/*" {
  capabilities = ["create", "read", "update"]
}

path "secret/metadata/ft_transcendence/*" {
  capabilities = ["list", "read"]
}

path "auth/approle/role/agent/role-id" {
  capabilities = ["read"]
}

path "auth/approle/role/agent/secret-id" {
  capabilities = ["create", "update"]
}
