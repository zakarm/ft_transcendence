from django.db import models


class ScoreContract(models.Model):
    """A copy of the TournamentScores contract that this server put on a blockchain.

    Only the wallet that created a contract can add scores to it. A new wallet or a new chain
    therefore gets its own contract, and the finished tournaments are recorded there again.
    """

    chain_id = models.BigIntegerField()
    owner = models.CharField(max_length=42)
    transaction = models.CharField(max_length=66)
    address = models.CharField(max_length=42, blank=True)  # Empty until the chain has it.

    class Meta:
        db_table = "ScoreContracts"


class ScoreRecord(models.Model):
    """The transaction that put a tournament in a contract."""

    contract = models.ForeignKey(ScoreContract, models.CASCADE, related_name="records")
    tournament = models.ForeignKey(
        "game.Tournaments", models.CASCADE, related_name="score_records"
    )
    transaction = models.CharField(max_length=66)
    block = models.BigIntegerField(blank=True, null=True)
    recorded_at = models.DateTimeField(blank=True, null=True)  # Empty until the chain has it.

    class Meta:
        db_table = "ScoreRecords"
        unique_together = (("contract", "tournament"),)


class PlayerSecret(models.Model):
    """What links a player to their hash on the blockchain. Without it nobody can."""

    tournament = models.ForeignKey("game.Tournaments", models.CASCADE)
    user = models.ForeignKey("authentication.User", models.CASCADE)
    secret = models.CharField(max_length=64)

    class Meta:
        db_table = "PlayerSecrets"
        unique_together = (("tournament", "user"),)
