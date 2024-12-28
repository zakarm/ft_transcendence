# The agent only reads the secrets it hands to the services
path "secret/data/ft_transcendence/*" {
  capabilities = ["read"]
}
