"""The results of a finished tournament, compared with what the blockchain says."""

import logging

from django.core.cache import cache

from .bracket import ROUNDS, read_bracket
from .chain import Chain, get_chain_name, get_page, hash_player, is_enabled
from .models import PlayerSecret, ScoreContract
from .publisher import find_contract, wake

logger = logging.getLogger(__name__)

READ_SECONDS = 5
# A record can't change, so the chain is only asked again to notice that it was replaced.
CACHE_SECONDS = 10 * 60


def get_results(tournament):
    bracket = read_bracket(tournament)
    return {
        "tournament_id": tournament.pk,
        "tournament_name": tournament.tournament_name,
        "tournament_end": tournament.tournament_end,
        "matches": bracket and [
            {
                "match_id": match.match_id,
                "round": round_name,
                "players": [
                    {
                        "name": seat.user.display_name or seat.name,
                        "photoUrl": seat.user.image_url,
                        "score": seat.score,
                        "status": seat is match.winner,
                    }
                    for seat in match.seats
                ],
            }
            for round_name, match in zip(ROUNDS, bracket.matches)
        ],
        "proof": get_proof(tournament, bracket),
    }


def get_proof(tournament, bracket):
    """status is one of:

    off          this server uses no blockchain
    waiting      the scores are not on it yet
    unreachable  they are, but it can't be read now
    verified     they are the same there
    different    they are not
    """
    if not is_enabled() or bracket is None:
        return {"status": "off"}
    try:
        chain = Chain(timeout=READ_SECONDS)
        contract = find_contract(chain)
        row = contract and contract.records.filter(
            tournament=tournament, recorded_at__isnull=False
        ).first()
        found = row and read_cached(chain, contract, tournament.pk)
    except Exception as error:
        logger.warning("Could not read the blockchain (%s)", type(error).__name__)
        row = tournament.score_records.filter(recorded_at__isnull=False).last()
        return {"status": "unreachable", **describe(row)} if row else {"status": "waiting"}
    if row and not found:
        # The chain lost the block, or the local test chain was deleted. Record it again.
        contract.records.filter(pk=row.pk).update(recorded_at=None)
    if not found:
        wake()
        return {"status": "waiting"}
    return {**describe(row), **compare(tournament, bracket, found)}


def read_cached(chain, contract: ScoreContract, tournament_id):
    key = f"chain-record-{contract.chain_id}-{contract.address}-{tournament_id}"
    found = cache.get(key)
    if found is None and chain.has_contract(contract.address):
        found = chain.read(contract.address, tournament_id)
        cache.set(key, found, CACHE_SECONDS)
    return found


def describe(row):
    chain_id, address = row.contract.chain_id, row.contract.address
    return {
        "chain": get_chain_name(chain_id),
        "contract": address,
        "contract_url": get_page(chain_id, "address", address),
        "transaction": row.transaction,
        "transaction_url": get_page(chain_id, "tx", row.transaction),
        "block": row.block,
        "recorded_at": row.recorded_at,
    }


def compare(tournament, bracket, found):
    secrets = dict(
        PlayerSecret.objects.filter(tournament=tournament).values_list("user_id", "secret")
    )
    scores = bracket.scores
    same_scores = [
        scores[place : place + 2] == found.scores[place : place + 2]
        for place in range(0, len(scores), 2)
    ]
    # None for a player who deleted their account: nobody can tell whose hash it is any more.
    same_players = [
        None
        if seat.user_id not in secrets
        else bytes(hash_player(secrets[seat.user_id], seat.user_id)) == found.players[number]
        for number, seat in enumerate(bracket.players)
    ]
    same_end = int(tournament.tournament_end.timestamp()) == found.ended_at
    is_same = same_end and all(same_scores) and False not in same_players
    return {
        "status": "verified" if is_same else "different",
        "same_scores": same_scores,
        "players": [
            {"hash": f"0x{player.hex()}", "is_same": same}
            for player, same in zip(found.players, same_players)
        ],
    }
