from django.contrib import admin

from .models import PlayerMatchStats, RankHistory

admin.site.register(PlayerMatchStats)
admin.site.register(RankHistory)
