FROM node:22-slim

# Anvil, the test node of the Foundry project, from its official npm package.
RUN npm install --global @foundry-rs/anvil@1.7.1

# Docker gives a new volume the owner of this folder. The program doesn't run as root.
RUN mkdir /chain && chown node:node /chain
USER node

# A private Ethereum chain for tests, kept in one file. A block is made for each transaction.
# --silent, because the start-up message lists the keys of its test accounts.
CMD ["anvil", "--host", "0.0.0.0", "--chain-id", "31337", "--state", "/chain/state.json", "--state-interval", "30", "--silent"]
