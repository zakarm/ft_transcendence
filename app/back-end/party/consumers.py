"""The WebSocket of the lobby page."""

from channels.db import database_sync_to_async

from career.ranks import get_crests
from dashboards.notify import push
from game.consumers import PlayerConsumer
from game.invitations import find_friend

from . import lobby
from .invitations import forget_invitation, invite


class PartyConsumer(PlayerConsumer):
    """Opens the player's party, or joins the one in the address."""

    party = None

    async def open(self):
        crests = await database_sync_to_async(get_crests)(self.user)
        wanted, left = self.params.get("party"), None
        character = self.params.get("character")
        # Nothing is awaited until the player has their place, so two can't take the last one.
        problem = lobby.find_refusal(wanted, self.user.id) if wanted else None
        if wanted and not problem:
            left, before = lobby.move(self.user, crests, self, wanted, character)
            self.party = lobby.parties[wanted]
        else:
            self.party, before = lobby.enter(self.user, crests, self, character)
        if before:
            before.party = None
            # Two pages would otherwise take the place from each other again and again.
            await before.tell(action="moved")
        if left:
            await left.tell()
        if problem:
            await self.tell(action="problem", problem=problem)
        if wanted:
            await database_sync_to_async(self.clear_invitation)(wanted)
        await self.party.tell()

    def clear_invitation(self, party_id):
        forget_invitation(self.user, party_id)
        push(self.user)

    async def disconnect(self, close_code):
        if self.party:
            self.party.disconnect(self.user.id, self)
            await self.party.tell()

    async def obey(self, message):
        party, action = self.party, message.get("action")
        if party is None:
            return
        is_host = party.host_id == self.user.id
        if action == "invite":
            await self.invite(party, str(message.get("username")))
        elif action == "leave" and len(party.members) > 1:
            await self.leave(party)
        elif action == "show_as":
            party.show_as(self.user.id, message.get("character"))
            await party.tell()
        elif action == "choose" and is_host:
            party.choose(message)
            await party.tell()
        elif action == "remove" and is_host and message.get("id") != self.user.id:
            await self.remove(party, message.get("id"))
        elif action == "start" and is_host:
            if problem := await party.start():
                await self.tell(action="problem", problem=problem)

    async def invite(self, party, username):
        friend = await database_sync_to_async(find_friend)(self.user, username)
        # The party may have changed in the meantime.
        if friend is None or self.party is not party:
            await self.tell(action="problem", problem="not_friends")
        elif not party.can_invite(friend.id):
            await self.tell(action="problem", problem="invited")
        else:
            party.invite(friend)
            await database_sync_to_async(invite)(self.user, friend, party.id)
            await party.tell()

    async def leave(self, party):
        me = party.members[self.user.id]
        party.remove(self.user.id)
        self.party, _ = lobby.enter(self.user, me.crests, self, me.character)
        await party.tell()
        await self.party.tell()

    async def remove(self, party, user_id):
        """Take somebody out of the party. They need a new invitation to come back."""
        member = party.members.get(user_id)
        if member is None:
            # An invitation that wasn't answered yet.
            party.invited.pop(user_id, None)
        elif member.connection:
            page = member.connection
            await page.tell(action="problem", problem="removed")
            # They may have left by themselves while this was sent.
            if page.party is party:
                await page.leave(party)
            return
        else:
            party.remove(user_id)
        await party.tell()
