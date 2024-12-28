# The server, the setup and the agent share this image. They talk through a Unix socket in a
# volume, so none of them needs a network.
FROM hashicorp/vault:2.2.3

USER root

COPY server.hcl /vault/config/server.hcl
COPY secrets.conf policies prometheus-web.yml.ctmpl /vault/ft/
COPY --chmod=755 server.sh setup.sh agent.sh agent-ready.sh /usr/local/bin/

# A new volume takes over the owner of the folder it is mounted on
RUN mkdir -p /vault/data /vault/keys /vault/agent /vault/socket && \
    chown vault:vault /vault/data /vault/keys /vault/socket && \
    chmod 700 /vault/data /vault/keys /vault/agent

ENV VAULT_ADDR=unix:///vault/socket/vault.sock

USER vault

ENTRYPOINT []
CMD ["server.sh"]
