import os
import shelve
from typing import Iterable

import discord
from discord import Member
from discord.ext import commands
from discord.ui import UserSelect, View

GUILD = discord.Object(id=int(os.environ["DISCORD_GUILD_ID"]))
PARENT_ROLE = discord.Object(id=int(os.environ["DISCORD_PARENT_ROLE_ID"]))
CHILD_ROLE = discord.Object(id=int(os.environ["DISCORD_CHILD_ROLE_ID"]))


class Bot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.members = True  # allows managing roles
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=intents,
        )

    async def setup_hook(self) -> None:
        # Copy commands to server on startup
        self.tree.copy_global_to(guild=GUILD)
        await self.tree.sync(guild=GUILD)


bot = Bot()


class SelectChildrenView(View):
    @discord.ui.select(cls=UserSelect, min_values=0, max_values=5)
    async def select_users(
        self, interaction: discord.Interaction, select: UserSelect
    ) -> None:
        # Remove old children
        parent = interaction.user
        for child in get_children(parent):
            if not has_other_parents(child, parent):
                print(f"Unlinking {child} from {interaction.user}")
                await child.remove_roles(CHILD_ROLE)

        # Add new children
        children = select.values
        for child in children:
            print(f"Linking {child} to {interaction.user}")
            await child.add_roles(CHILD_ROLE)
        set_children(parent, children)

        # Finish the interaction
        await interaction.response.defer()


@bot.tree.command()
async def link(interaction: discord.Interaction):
    """Link your role with other users."""
    print(f"{interaction.user} linking")
    view = SelectChildrenView()
    await interaction.response.send_message(view=view, ephemeral=True)


@bot.event
async def on_member_update(before: Member, after: Member) -> None:
    if after.get_role(PARENT_ROLE.id):
        return
    parent = after
    children = get_children(parent)
    for child in children:
        if not has_other_parents(child, parent):
            print(f"{parent} lost parent role: unlinking {child}")
            await child.remove_roles(CHILD_ROLE)
    set_children(parent, [])


def get_children(parent: Member) -> set[Member]:
    children_ids = LINKS.get(str(parent.id), set())
    return {parent.guild.get_member(i) for i in children_ids}


def set_children(parent: Member, children: Iterable[Member]) -> None:
    LINKS[str(parent.id)] = {c.id for c in children}


def has_other_parents(child: Member, parent: Member) -> bool:
    return any(
        child.id in link_children
        for link_parent, link_children in LINKS.items()
        if int(link_parent) != parent.id
    )


with shelve.open("/data/links") as LINKS:
    bot.run(
        token=os.environ["DISCORD_TOKEN"],
        root_logger=True,
    )
