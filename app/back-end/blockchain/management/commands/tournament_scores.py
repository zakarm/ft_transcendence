from datetime import datetime, timezone

from django.core.management.base import BaseCommand, CommandError

from blockchain.bracket import ROUNDS
from blockchain.chain import Chain, get_chain_name, is_enabled
from blockchain.publisher import find_contract


class Command(BaseCommand):
    help = "Reads tournament scores straight from the blockchain, without the database's copy."

    def add_arguments(self, parser):
        parser.add_argument("tournament_id", type=int, nargs="?", help="all of them if left out")

    def handle(self, *args, tournament_id=None, **options):
        if not is_enabled():
            raise CommandError("Set BLOCKCHAIN_RPC_URL and BLOCKCHAIN_PRIVATE_KEY first.")
        chain = Chain()
        contract = find_contract(chain)
        if contract is None or not contract.address:
            raise CommandError("No tournament was recorded yet.")
        self.stdout.write(f"{get_chain_name(contract.chain_id)}, contract {contract.address}")
        functions = chain.contract(contract.address).functions
        ids = [tournament_id]
        if tournament_id is None:
            ids = [functions.idAt(index).call() for index in range(functions.count().call())]
        for number in ids:
            self.show(chain, contract, functions, number)

    def show(self, chain, contract, functions, tournament_id):
        found = chain.read(contract.address, tournament_id)
        if found is None:
            raise CommandError(f"Tournament {tournament_id} is not on the blockchain.")
        ended = datetime.fromtimestamp(found.ended_at, timezone.utc)
        self.stdout.write(f"\nTournament {tournament_id}, ended {ended:%Y-%m-%d %H:%M} UTC")
        for number, round_name in enumerate(ROUNDS):
            one, two, score_one, score_two, winner = functions.getMatch(
                tournament_id, number
            ).call()
            self.stdout.write(
                f"  {round_name:<14}{short(one)} {score_one}-{score_two} {short(two)}"
                f"  winner {short(winner)}"
            )


def short(player):
    return f"0x{player.hex()[:8]}"
