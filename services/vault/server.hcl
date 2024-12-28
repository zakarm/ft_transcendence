storage "raft" {
  path    = "/vault/data"
  node_id = "vault"
}

# The setup and the agent use this socket. Only containers that mount its volume can reach it.
listener "unix" {
  address     = "/vault/socket/vault.sock"
  socket_mode = "660"
}

# The storage needs a TCP address too. The container has no network, so nothing outside can use it.
listener "tcp" {
  address         = "127.0.0.1:8200"
  cluster_address = "127.0.0.1:8201"
  tls_disable     = true
}

api_addr     = "http://127.0.0.1:8200"
cluster_addr = "https://127.0.0.1:8201"

# Raft maps its file into memory, which mlock would pin as a whole
disable_mlock = true
ui            = false
