"""Copies finished tournaments to the blockchain, in the background.

What is left to do always follows from the database, so nothing is lost when the server stops, the
chain can't be reached or its settings change: the next run picks up the rest.
"""

import logging
import secrets
import threading
from datetime import datetime, timezone

from django.db import close_old_connections, connection

from authentication.models import DELETED_EMAIL_DOMAIN
from game.models import Tournaments

from .bracket import read_bracket
from .chain import LOCAL, Chain, ChainError, hash_player, is_enabled
from .models import PlayerSecret, ScoreContract, ScoreRecord

logger = logging.getLogger(__name__)

FIRST_RETRY_SECONDS = 15
LAST_RETRY_SECONDS = 15 * 60

_lock = threading.Lock()
_news = threading.Event()
_thread = None


def wake():
    """Record what isn't on the blockchain yet. Returns at once."""
    global _thread
    if not is_enabled():
        return
    with _lock:
        _news.set()
        if _thread is None:
            _thread = threading.Thread(target=_work, name="blockchain", daemon=True)
            _thread.start()


def _work():
    global _thread
    delay = FIRST_RETRY_SECONDS
    while True:
        _news.clear()
        close_old_connections()
        try:
            publish()
            is_done = True
        except Exception as error:
            is_done = False
            # The type only: messages of a node can hold its address, with the key of the account.
            logger.warning(
                "Tournament scores are not on the blockchain yet (%s). Next try in %s seconds.",
                error if isinstance(error, ChainError) else type(error).__name__,
                delay,
            )
        finally:
            connection.close()
        if is_done:
            with _lock:
                if not _news.is_set():
                    _thread = None
                    return
            delay = FIRST_RETRY_SECONDS
        else:
            _news.wait(delay)
            delay = min(2 * delay, LAST_RETRY_SECONDS)


def publish(chain=None):
    """Record every finished tournament that the current contract doesn't have."""
    finished = Tournaments.objects.filter(tournament_end__isnull=False)
    if not finished.exists():
        return
    chain = chain or Chain()
    contract = get_contract(chain)
    recorded = contract.records.filter(recorded_at__isnull=False).values("tournament")
    for tournament in finished.exclude(pk__in=recorded).order_by("tournament_end"):
        bracket = read_bracket(tournament)
        if bracket:
            record(chain, contract, tournament, bracket)


def find_contract(chain):
    return ScoreContract.objects.filter(
        chain_id=chain.chain_id, owner=chain.account.address
    ).last()


def get_contract(chain):
    """The contract of this server on this chain. It is created the first time."""
    contract = find_contract(chain)
    if contract and contract.address:
        if chain.has_contract(contract.address):
            return contract
        if chain.chain_id != LOCAL:
            raise ChainError(f"Contract {contract.address} was not found")
        # The local test chain was deleted and starts again.
        contract = None
    if contract is None or not chain.is_under_way(contract.transaction):
        chain.fund()
        signed = chain.sign_deployment()
        contract = contract or ScoreContract(
            chain_id=chain.chain_id, owner=chain.account.address
        )
        # Saved before it is sent, so that a restart in between doesn't pay for it twice.
        contract.transaction = signed.hash.to_0x_hex()
        contract.save()
        chain.send(signed)
    contract.address = chain.wait(contract.transaction)["contractAddress"]
    contract.save()
    logger.info("Created contract %s on chain %s", contract.address, contract.chain_id)
    return contract


def record(chain, contract, tournament, bracket):
    row = ScoreRecord.objects.filter(contract=contract, tournament=tournament).first()
    found = chain.read(contract.address, tournament.pk)
    if found is None:
        if row is None or not chain.is_under_way(row.transaction):
            signed = chain.sign_record(
                contract.address,
                tournament.pk,
                int(tournament.tournament_end.timestamp()),
                [hash_seat(tournament, seat) for seat in bracket.players],
                bracket.scores,
            )
            row = row or ScoreRecord(contract=contract, tournament=tournament)
            row.transaction = signed.hash.to_0x_hex()
            row.save()
            chain.send(signed)
        chain.wait(row.transaction)
        found = chain.read(contract.address, tournament.pk)
        if found is None:
            raise ChainError(f"Tournament {tournament.pk} is not in the contract")
    row = row or ScoreRecord(contract=contract, tournament=tournament)
    row.transaction = chain.find_transaction(contract.address, tournament.pk, found.block)
    row.block = found.block
    row.recorded_at = datetime.fromtimestamp(found.recorded_at, timezone.utc)
    row.save()
    logger.info("Tournament %s is on the blockchain: %s", tournament.pk, row.transaction)


def hash_seat(tournament, seat):
    if seat.user.email.endswith(f"@{DELETED_EMAIL_DOMAIN}"):
        return secrets.token_bytes(32)
    row, _ = PlayerSecret.objects.get_or_create(
        tournament=tournament, user=seat.user, defaults={"secret": secrets.token_hex(32)}
    )
    return bytes(hash_player(row.secret, seat.user_id))
