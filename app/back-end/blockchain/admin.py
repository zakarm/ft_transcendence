from django.contrib import admin

from .models import ScoreContract, ScoreRecord


# PlayerSecret stays out on purpose: it is only useful to link a hash to a person.
@admin.register(ScoreContract)
class ScoreContractAdmin(admin.ModelAdmin):
    list_display = ("address", "chain_id", "owner")


@admin.register(ScoreRecord)
class ScoreRecordAdmin(admin.ModelAdmin):
    list_display = ("tournament", "contract", "block", "recorded_at", "transaction")
