"""Talks to an Ethereum node. The only file that knows web3."""

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from django.conf import settings

ARTIFACT = Path(__file__).parent / "contracts" / "TournamentScores.json"

ETHEREUM = 1
LOCAL = 31337
CHAINS = {
    LOCAL: ("Local test chain", None),
    11155111: ("Ethereum Sepolia testnet", "https://sepolia.etherscan.io"),
    560048: ("Ethereum Hoodi testnet", "https://hoodi.etherscan.io"),
}
MINING_SECONDS = 180
LOCAL_FUNDS = 10**20  # 100 test ether, in wei


class ChainError(Exception):
    """The chain can't be used now, or gave an answer that makes no sense."""


@dataclass
class ChainRecord:
    """What the contract holds about one tournament."""

    ended_at: int
    recorded_at: int
    block: int
    scores: list
    players: list


def is_enabled():
    return bool(settings.BLOCKCHAIN_RPC_URL and settings.BLOCKCHAIN_PRIVATE_KEY)


def get_chain_name(chain_id):
    return CHAINS.get(chain_id, (f"Chain {chain_id}", None))[0]


def get_page(chain_id, kind, value):
    """The address of a transaction ("tx") or contract ("address") in a public explorer."""
    explorer = CHAINS.get(chain_id, (None, None))[1]
    return f"{explorer}/{kind}/{value}" if explorer and value else None


def hash_player(secret, user_id):
    from web3 import Web3

    return Web3.solidity_keccak(["bytes32", "uint256"], [bytes.fromhex(secret), user_id])


class Chain:
    def __init__(self, timeout=20):
        # Takes a second and 40 MB, so only servers that use a blockchain load it.
        from web3 import Web3

        self.web3 = Web3(self.make_provider(Web3, timeout))
        self.account = self.web3.eth.account.from_key(settings.BLOCKCHAIN_PRIVATE_KEY)

    @staticmethod
    def make_provider(web3_class, timeout):
        return web3_class.HTTPProvider(
            settings.BLOCKCHAIN_RPC_URL, request_kwargs={"timeout": timeout}
        )

    @cached_property
    def chain_id(self):
        chain_id = self.web3.eth.chain_id
        if chain_id == ETHEREUM:
            raise ChainError("BLOCKCHAIN_RPC_URL is the real Ethereum network. Use a test network.")
        return chain_id

    @cached_property
    def artifact(self):
        return json.loads(ARTIFACT.read_text())

    def contract(self, address):
        return self.web3.eth.contract(address=address, abi=self.artifact["abi"])

    def has_contract(self, address):
        return bool(self.web3.eth.get_code(address))

    def fund(self):
        """A new wallet on the local test chain is empty. Public test networks have faucets."""
        address = self.account.address
        if self.chain_id == LOCAL and not self.web3.eth.get_balance(address):
            self.web3.provider.make_request("anvil_setBalance", [address, hex(LOCAL_FUNDS)])

    def sign_deployment(self):
        contract = self.web3.eth.contract(
            abi=self.artifact["abi"], bytecode=self.artifact["bytecode"]
        )
        return self._sign(contract.constructor())

    def sign_record(self, address, tournament_id, ended_at, players, scores):
        call = self.contract(address).functions.record(tournament_id, ended_at, players, scores)
        return self._sign(call)

    def _sign(self, call):
        address = self.account.address
        # One transaction is under way at a time, so the next number is that of the last mined one.
        transaction = call.build_transaction(
            {"from": address, "nonce": self.web3.eth.get_transaction_count(address)}
        )
        return self.account.sign_transaction(transaction)

    def send(self, signed):
        self.web3.eth.send_raw_transaction(signed.raw_transaction)

    def is_under_way(self, transaction):
        """Whether a transaction that was sent before is mined, or still can be."""
        from web3.exceptions import TransactionNotFound

        try:
            self.web3.eth.get_transaction(transaction)
        except TransactionNotFound:
            return False
        try:
            return self.web3.eth.get_transaction_receipt(transaction)["status"] == 1
        except TransactionNotFound:
            return True

    def wait(self, transaction):
        receipt = self.web3.eth.wait_for_transaction_receipt(transaction, timeout=MINING_SECONDS)
        if receipt["status"] != 1:
            raise ChainError(f"Transaction {transaction} was refused")
        return receipt

    def read(self, address, tournament_id):
        """Returns None if the contract doesn't have the tournament."""
        functions = self.contract(address).functions
        if not functions.isRecorded(tournament_id).call():
            return None
        ended_at, recorded_at, block, scores, players = functions.getTournament(
            tournament_id
        ).call()
        return ChainRecord(ended_at, recorded_at, block, list(scores), list(players))

    def find_transaction(self, address, tournament_id, block):
        """The transaction that recorded a tournament, from the event it left in its block."""
        events = self.contract(address).events.TournamentRecorded.get_logs(
            from_block=block, to_block=block, argument_filters={"id": tournament_id}
        )
        if not events:
            raise ChainError(f"No event for tournament {tournament_id} in block {block}")
        return events[0]["transactionHash"].to_0x_hex()
