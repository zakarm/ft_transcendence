import json
import logging
from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from eth_tester import EthereumTester, PyEVMBackend
from rest_framework.test import APIClient, APITestCase
from web3 import EthereumTesterProvider, Web3

from authentication.tests import PASSWORD, create_user
from dashboards.tests import CHANNEL_LAYERS
from game.models import Match, MatchPlayer, Tournaments, Tournamentsmatches
from stats.tests import play

from . import publisher
from .bracket import read_bracket
from .chain import Chain, hash_player, is_enabled
from .models import PlayerSecret, ScoreContract, ScoreRecord

PLAYERS = [bytes([number]) * 32 for number in range(1, 9)]
# Players 1, 4, 5 and 7 win their quarter-final, then 4 and 5 their semi-final, and 5 the final.
SCORES = [7, 0, 3, 7, 7, 6, 7, 1, 5, 7, 7, 2, 4, 7]


class BlockchainMixin:
    """An Ethereum chain in memory, with a wallet that has test ether."""

    def setUp(self):
        super().setUp()
        cache.clear()
        self.addCleanup(cache.clear)
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.use_new_chain()
        self.enterContext(
            mock.patch.object(Chain, "make_provider", lambda *args: self.provider)
        )
        # Tests call publish() themselves instead of waiting for the thread.
        self.wake = self.enterContext(mock.patch("blockchain.results.wake"))

    def use_new_chain(self):
        backend = PyEVMBackend()
        self.provider = EthereumTesterProvider(EthereumTester(backend))
        keys = [key.to_hex() for key in backend.account_keys]
        self.enterContext(
            override_settings(BLOCKCHAIN_RPC_URL="memory", BLOCKCHAIN_PRIVATE_KEY=keys[0])
        )
        self.other_key = keys[1]


class ContractTest(BlockchainMixin, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.chain = Chain()
        self.address = self.send(self.chain.sign_deployment())["contractAddress"]
        self.functions = self.chain.contract(self.address).functions

    def send(self, signed):
        self.chain.send(signed)
        return self.chain.wait(signed.hash)

    def record(self, tournament_id=5, players=PLAYERS, scores=SCORES):
        return self.send(
            self.chain.sign_record(self.address, tournament_id, 1000, players, scores)
        )

    def assert_refused(self, error, *args, **kwargs):
        # The test chain writes the first bytes of the error into its message.
        selector = str(bytes(Web3.keccak(text=error)[:4]))[2:-1]
        with self.assertRaises(Exception) as caught:
            self.record(*args, **kwargs)
        self.assertIn(selector, str(caught.exception))

    def test_scores_are_kept(self):
        receipt = self.record()
        found = self.chain.read(self.address, 5)
        self.assertEqual((found.scores, found.players), (SCORES, PLAYERS))
        self.assertEqual((found.ended_at, found.block), (1000, receipt["blockNumber"]))
        self.assertIsNone(self.chain.read(self.address, 6))
        self.assertEqual((self.functions.count().call(), self.functions.idAt(0).call()), (1, 5))

    def test_every_match_knows_its_players(self):
        self.record()
        matches = [self.functions.getMatch(5, number).call() for number in range(7)]
        self.assertEqual(
            [tuple(PLAYERS.index(match[place]) + 1 for place in (0, 1, 4)) for match in matches],
            [(1, 2, 1), (3, 4, 4), (5, 6, 5), (7, 8, 7), (1, 4, 4), (5, 7, 5), (4, 5, 5)],
        )
        self.assertEqual(tuple(matches[6][2:4]), (4, 7))
        self.assertEqual(self.functions.getChampion(5).call(), PLAYERS[4])

    def test_scores_can_not_be_replaced(self):
        self.record()
        self.assert_refused("AlreadyRecorded(uint256)", scores=[7, 0] * 7)
        self.assertEqual(self.chain.read(self.address, 5).scores, SCORES)

    def test_results_must_make_sense(self):
        self.assert_refused("Draw(uint256)", scores=[7, 7] + SCORES[2:])
        self.assert_refused("MissingPlayer(uint256)", players=[*PLAYERS[:7], bytes(32)])

    def test_only_the_owner_can_record(self):
        with override_settings(BLOCKCHAIN_PRIVATE_KEY=self.other_key):
            self.chain = Chain()
        self.assert_refused("NotOwner()")

    def test_a_missing_tournament_or_match(self):
        self.record()
        for call in (
            self.functions.getTournament(9),
            self.functions.getMatch(5, 7),
            self.functions.getChampion(9),
        ):
            with self.assertRaises(Exception):
                call.call()


@override_settings(CHANNEL_LAYERS=CHANNEL_LAYERS)
class TournamentTestCase(BlockchainMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.players = [create_user(f"player{number}") for number in range(1, 9)]
        self.cup = self.add_cup("cup")
        self.client.force_authenticate(self.players[0])

    def add_cup(self, name):
        cup = Tournaments.objects.create(
            tournament_name=name, tournament_start=timezone.now(), tournament_end=timezone.now()
        )
        p1, _, p3, p4, p5, p6, p7, p8 = self.players
        # In the order they end, which isn't the order of the bracket.
        for round_name, one, two, score_one, score_two in (
            ("quarter_final", p7, p8, 7, 1),
            ("quarter_final", p3, p4, 3, 7),
            ("quarter_final", p5, p6, 7, 6),
            ("quarter_final", p1, self.players[1], 7, 0),
            ("semi_final", p5, p7, 7, 2),
            ("semi_final", p1, p4, 5, 7),
            ("final", p4, p5, 4, 7),
        ):
            match = play(one, two, [1] * score_one + [2] * score_two, mode="tournament")
            Tournamentsmatches.objects.create(
                tournament=cup, match=match, tournament_round=round_name
            )
        return cup

    def results(self, cup=None):
        response = self.client.get(f"/api/tournaments/{(cup or self.cup).pk}/results")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def proof(self, cup=None):
        return self.results(cup)["proof"]


class PublishTest(TournamentTestCase):
    def test_a_finished_tournament_is_recorded_once(self):
        for _ in range(2):
            publisher.publish()
        row = ScoreRecord.objects.get()
        found = Chain().read(row.contract.address, self.cup.pk)
        self.assertEqual(found.scores, SCORES)
        self.assertEqual(found.block, row.block)
        self.assertEqual(Chain().web3.eth.block_number, 2)  # The contract, then the scores.
        for user, player in zip(self.players, found.players):
            secret = PlayerSecret.objects.get(user=user).secret
            self.assertEqual(bytes(hash_player(secret, user.pk)), player)

    def test_all_that_is_missing_is_recorded(self):
        publisher.publish()
        self.add_cup("second")
        self.add_cup("third")
        Tournaments.objects.create(tournament_name="open", tournament_start=timezone.now())
        publisher.publish()
        self.assertEqual(ScoreRecord.objects.filter(recorded_at__isnull=False).count(), 3)
        self.assertEqual(ScoreContract.objects.count(), 1)

    def test_an_incomplete_old_tournament_is_left_out(self):
        self.cup.tournamentsmatches_set.filter(tournament_round="semi_final").first().delete()
        self.assertIsNone(read_bracket(self.cup))
        second = self.add_cup("second")
        publisher.publish()
        self.assertEqual(ScoreRecord.objects.get().tournament, second)
        self.assertEqual(self.results()["matches"], None)
        self.assertEqual(self.proof(), {"status": "off"})

    def test_a_stop_after_sending_does_not_record_twice(self):
        for step in ("wait", "find_transaction"):
            with mock.patch.object(Chain, step, side_effect=OSError), self.assertRaises(OSError):
                publisher.publish()
        publisher.publish()
        self.assertEqual(Chain().web3.eth.block_number, 2)
        self.assertEqual(ScoreContract.objects.count(), 1)
        self.assertIsNotNone(ScoreRecord.objects.get().recorded_at)

    def test_a_transaction_that_got_lost_is_sent_again(self):
        with mock.patch.object(Chain, "send"), mock.patch.object(
            Chain, "wait", side_effect=OSError
        ), self.assertRaises(OSError):
            publisher.publish()
        publisher.publish()
        self.assertIsNotNone(ScoreRecord.objects.get().recorded_at)

    def test_a_new_wallet_gets_its_own_contract(self):
        publisher.publish()
        with override_settings(BLOCKCHAIN_PRIVATE_KEY=self.other_key):
            publisher.publish()
            self.assertEqual(self.proof()["status"], "verified")
        self.assertEqual(ScoreContract.objects.count(), 2)
        self.assertEqual(ScoreRecord.objects.count(), 2)

    def test_the_real_ethereum_network_is_refused(self):
        with mock.patch("blockchain.chain.ETHEREUM", Chain().chain_id):
            with self.assertRaisesMessage(Exception, "Use a test network"):
                publisher.publish()

    def test_without_settings_nothing_happens(self):
        with override_settings(BLOCKCHAIN_PRIVATE_KEY=None):
            self.assertFalse(is_enabled())
            publisher.wake()
            self.assertIsNone(publisher._thread)
            self.assertEqual(self.proof(), {"status": "off"})


class ResultsTest(TournamentTestCase):
    def test_the_bracket_is_in_order(self):
        matches = self.results()["matches"]
        self.assertEqual(
            [[player["name"][-1] for player in match["players"]] for match in matches],
            [list("12"), list("34"), list("56"), list("78"), list("14"), list("57"), list("45")],
        )
        self.assertEqual([p["status"] for p in matches[-1]["players"]], [False, True])

    def test_waiting_then_verified(self):
        self.assertEqual(self.proof(), {"status": "waiting"})
        self.wake.assert_called_once()
        publisher.publish()
        proof = self.proof()
        self.assertEqual(proof["status"], "verified")
        self.assertEqual(proof["same_scores"], [True] * 7)
        self.assertEqual(proof["transaction"], ScoreRecord.objects.get().transaction)

    def test_a_changed_score_is_noticed(self):
        publisher.publish()
        self.assertEqual(self.proof()["status"], "verified")
        MatchPlayer.objects.filter(
            match__tournamentsmatches__tournament_round="final", user=self.players[3]
        ).update(score=6)
        proof = self.proof()
        self.assertEqual(proof["status"], "different")
        self.assertEqual(proof["same_scores"], [True] * 6 + [False])

    def test_a_replaced_player_is_noticed(self):
        publisher.publish()
        eve = create_user("eve")
        MatchPlayer.objects.filter(user=self.players[7]).update(user=eve)
        PlayerSecret.objects.filter(user=self.players[7]).update(user=eve)
        proof = self.proof()
        self.assertEqual(proof["status"], "different")
        self.assertEqual([p["is_same"] for p in proof["players"]], [True] * 7 + [False])

    def test_the_page_works_while_the_chain_is_away(self):
        with mock.patch.object(Chain, "make_provider", side_effect=OSError):
            self.assertEqual(self.proof(), {"status": "waiting"})
        publisher.publish()
        with mock.patch.object(Chain, "make_provider", side_effect=OSError):
            proof = self.proof()
        self.assertEqual(proof["status"], "unreachable")
        self.assertTrue(proof["transaction"])

    def test_only_finished_tournaments_and_signed_in_players(self):
        cup = Tournaments.objects.create(tournament_name="open", tournament_start=timezone.now())
        for number in (cup.pk, 999999):
            self.assertEqual(self.client.get(f"/api/tournaments/{number}/results").status_code, 404)
        response = APIClient().get(f"/api/tournaments/{self.cup.pk}/results")
        self.assertEqual(response.status_code, 401)

    def test_the_command_reads_the_chain(self):
        publisher.publish()
        Match.objects.update(score_user_one=0, score_user_two=0)
        MatchPlayer.objects.update(score=0)
        output = StringIO()
        call_command("tournament_scores", stdout=output)
        self.assertIn(f"Tournament {self.cup.pk}, ended", output.getvalue())
        self.assertRegex(output.getvalue(), r"final +0x\w{8} 4-7 0x\w{8}")


class LocalChainTest(TournamentTestCase):
    """The local test chain can be deleted, so what was on it is recorded again."""

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.object(Chain, "chain_id", 31337))

    def test_a_deleted_chain_is_filled_again(self):
        publisher.publish()
        self.use_new_chain()
        cache.clear()
        # The new test chain has another chain id inside, which only matters for signing.
        self.assertEqual(self.proof(), {"status": "waiting"})
        self.wake.assert_called_once()
        publisher.publish()
        self.assertEqual(self.proof()["status"], "verified")
        self.assertEqual(ScoreContract.objects.count(), 2)


class PrivacyTest(TournamentTestCase):
    def test_a_deleted_player_can_not_be_found_on_the_chain(self):
        publisher.publish()
        champion = self.players[4]
        self.client.force_authenticate(champion)
        exported = self.client.post(
            "/api/account/export", {"current_password": PASSWORD}, format="json"
        )
        keys = json.loads(exported.content)["blockchain"][0]
        self.assertEqual(
            Web3.solidity_keccak(["bytes32", "uint256"], [keys["secret"], keys["player_id"]]),
            Chain().contract(ScoreContract.objects.get().address)
            .functions.getChampion(self.cup.pk).call(),
        )
        response = self.client.post(
            "/api/account/delete",
            {"current_password": PASSWORD, "username": champion.username},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(PlayerSecret.objects.filter(user_id=champion.pk).exists())
        self.client.force_authenticate(self.players[0])
        proof = self.proof()
        self.assertEqual(proof["status"], "verified")
        self.assertEqual([p["is_same"] for p in proof["players"]].count(None), 1)

    def test_who_left_before_gets_a_hash_that_leads_to_nobody(self):
        self.client.post(
            "/api/account/delete",
            {"current_password": PASSWORD, "username": "player1"},
            format="json",
        )
        publisher.publish()
        self.assertEqual(PlayerSecret.objects.count(), 7)
        self.client.force_authenticate(self.players[1])
        self.assertEqual(self.proof()["status"], "verified")
