"""URA | Alliances - free alliance bot (discord.py 2.6+, Components V2, SQLite).

Setup in your server (owner / Manage Server):
  /request-channel #channel   -> where the Partnership Request panel lives
  /alliance-channel #channel  -> where finished partnerships are posted
  /unally [code]              -> cancel a partnership by Alliance ID (staff can use any code)
"""
import os
import random
import re
import sqlite3
import string
import time

from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
DB_PATH = os.getenv("DB_PATH", "alliances.sqlite3")
MIN_MEMBERS = 50
ACCENT = discord.Colour(0x000000)  # black border (0x1E1F22 gives a subtle visible edge on dark theme)
SHOW_SERVER_ICON = True  # set False to remove the allied server's icon from listings too

# Custom handshake emoji. On startup the bot looks for an application emoji named "handshake";
# if it doesn't exist it uploads handshake.png (next to this file) automatically.
# To use an emoji you already have, put its full form in .env, e.g. HANDSHAKE_EMOJI=<:handshake:123456789012345678>
HANDSHAKE_NAME = "handshake"
HANDSHAKE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "handshake.png")
handshake = discord.PartialEmoji.from_str("🤝")  # fallback until the custom one loads

# Default bios: 15 variants per server type. One is picked at random every time (never the same one twice in a row).
# Each entry is (what_is_your_server, why_join). {name} is replaced with the server's name.
DEFAULT_BIOS = {
    "clan": [
        (
            "{name} is a TSB clan built on teamwork, discipline and steady improvement. "
            "We train together, back each other up in fights, and push for the top as one squad.",
            "Join for active members, fair leadership and people who actually show up. "
            "New or experienced, you'll find a squad to grow with and allies who have your back.",
        ),
        (
            "{name} is a competitive TSB clan where every member fights for the squad. "
            "We spar, review our fights and sharpen our skills together every week.",
            "Join if you want active teammates, honest feedback and a clan that backs you in every fight. "
            "Whatever your skill level, there's a spot for you.",
        ),
        (
            "{name} is a close-knit TSB clan focused on loyalty and real improvement. "
            "Our members train daily and never leave a teammate fighting alone.",
            "You'll find reliable teammates, regular training and leaders who listen. "
            "If you want a clan that actually stays active, this is it.",
        ),
        (
            "{name} is a rising TSB clan with a simple goal: get stronger together. "
            "We run training sessions, group fights and friendly spars to keep everyone improving.",
            "Come grow with a squad that celebrates progress and helps you fix your weak spots. "
            "Everyone starts somewhere, and we'll help you climb.",
        ),
        (
            "{name} is an organized TSB clan that values discipline, respect and teamwork. "
            "We play as a unit and take every fight with a plan.",
            "Join for fair leadership, clear structure and a squad that respects its members. "
            "You'll always know where you stand and who has your back.",
        ),
        (
            "{name} is a TSB clan of dedicated players who love the grind. "
            "We hop into servers as a group, practice combos and help each other master the game.",
            "If you want to level up your gameplay with people who care, you belong here. "
            "Our members share tips, plays and wins every day.",
        ),
        (
            "{name} is a battle-ready TSB clan that stands strong against unfair fights. "
            "We protect our own and answer when our allies call for backup.",
            "Join a clan that never leaves you outnumbered. "
            "Strong teammates, quick backup and a squad that fights as one.",
        ),
        (
            "{name} is a TSB clan that mixes serious training with a good time. "
            "We take fights seriously, but we never forget to enjoy playing together.",
            "You'll get skilled teammates, active chats and plenty of fights to jump into. "
            "Come for the competition and stay for the squad.",
        ),
        (
            "{name} is a growing TSB clan built by players who wanted a better team experience. "
            "We focus on activity, communication and loyalty.",
            "Join for active members, clear communication and leaders who show up. "
            "We want players who commit, and a clan that commits back.",
        ),
        (
            "{name} is a TSB clan where skill meets teamwork. "
            "We study the meta, refine our strategies and bring that energy to every fight.",
            "New or experienced, you'll learn faster with teammates who share what works. "
            "Join us and turn good fights into great ones.",
        ),
        (
            "{name} is a tight, active TSB clan that fights for its name. "
            "Our squad trains hard, plays fair and always shows up for its members.",
            "If you want real teamwork and no empty promises, join us. "
            "Our members stand together in every fight, win or lose.",
        ),
        (
            "{name} is a dedicated TSB clan with a strong sense of unity. "
            "We organize regular sessions, group up for big fights and keep our members sharp.",
            "Join a clan that rewards effort and treats every member with respect. "
            "Great teammates and constant action are waiting for you.",
        ),
        (
            "{name} is a TSB clan that believes strong teams are built on trust. "
            "We have each other's backs and keep our squad active and motivated.",
            "Find a home where your effort is noticed and your growth matters. "
            "Join us and fight alongside people who truly have your back.",
        ),
        (
            "{name} is a fearless TSB clan that takes on any challenge as a team. "
            "We train, strategize and push each other to be better every day.",
            "Join for the action, the teamwork and the push to improve. "
            "With us you'll never fight alone.",
        ),
        (
            "{name} is a loyal TSB clan with a hunger to improve. "
            "From practice sessions to big fights, our squad moves together.",
            "Be part of a team that celebrates your wins and helps you through your losses. "
            "Active players, fair leaders and allies ready to help.",
        ),
    ],
    "community": [
        (
            "{name} is a friendly TSB community where players meet, hang out and find teammates. "
            "It's a relaxed place to talk strategy, share plays and join events.",
            "Come for the good company and stay for the events, helpful members and welcoming vibe. "
            "Everyone is welcome to learn, play and grow with us.",
        ),
        (
            "{name} is an active TSB community for players who love the game. "
            "Chat, share clips, find teammates and jump into fights with people who enjoy it as much as you do.",
            "Join for friendly members, constant activity and a place where everyone fits in. "
            "There's always someone online to play with.",
        ),
        (
            "{name} is a welcoming TSB hub where players learn, trade tips and find their squad. "
            "Beginners and veterans share the same space.",
            "Get advice from experienced players, find teammates and never run out of people to fight with. "
            "Come hang out and level up.",
        ),
        (
            "{name} is a laid-back TSB community with a competitive streak. "
            "We host events, spar sessions and game nights for all skill levels.",
            "You'll find a friendly crowd, fun events and plenty of chances to improve. "
            "Join and make the game more fun.",
        ),
        (
            "{name} is a TSB community built around good vibes and great fights. "
            "Members meet here to talk strategy, form teams and celebrate clutch plays.",
            "Come for the fights, stay for the people. "
            "Our members are helpful, active and always ready for the next match.",
        ),
        (
            "{name} is a growing TSB community where everyone gets a voice. "
            "We share combos, post highlights and organize events for members.",
            "Join a server with real activity and a friendly staff team. "
            "Whatever your playstyle, you'll find people who share it.",
        ),
        (
            "{name} is a TSB community made for players who want more than random servers. "
            "Find teammates, join sessions and meet people who love the game.",
            "Skip playing alone. Here you'll find active chats, friendly faces "
            "and teammates ready to jump in whenever you are.",
        ),
        (
            "{name} is a TSB community focused on fun, fair play and helping each other improve. "
            "Everyone is welcome, from first-timers to top fighters.",
            "Join for helpful members, active events and a respectful environment. "
            "We keep the vibes good and the fights better.",
        ),
        (
            "{name} is an energetic TSB community that lives for good fights. "
            "We run events, tournaments and casual sessions throughout the week.",
            "There's always something happening here. "
            "Jump in, meet new friends and show off your skills.",
        ),
        (
            "{name} is a friendly TSB community where players share strategies, clips and funny moments. "
            "A relaxed server with an active, welcoming crowd.",
            "Join for easy-going members and a vibe that makes the game better. "
            "A great place to find sparring partners and friends.",
        ),
        (
            "{name} is a TSB community that brings players together. "
            "We help newcomers learn the game and give experienced players a place to show their skills.",
            "Whether you're learning or already great, you'll find your place here. "
            "Friendly members, real activity and a community that welcomes everyone.",
        ),
        (
            "{name} is a well-run TSB community with active staff and an even more active member base. "
            "We keep things organized, fair and fun.",
            "Join for a clean, friendly server with plenty to do. "
            "Fair moderation, great people and always someone ready to fight.",
        ),
        (
            "{name} is a TSB community built by players, for players. "
            "We celebrate skill, support improvement and keep the atmosphere welcoming.",
            "Come meet people who love TSB as much as you. "
            "Learn new tricks, find teammates and enjoy a community that has your back.",
        ),
        (
            "{name} is a lively TSB community with game nights, sparring sessions and endless talk about strategy. "
            "Every member helps make the server what it is.",
            "Join and be part of something active. "
            "Friendly people, fun events and a community that grows with you.",
        ),
        (
            "{name} is a TSB community where friendships and fights go hand in hand. "
            "We welcome players of every level and keep the energy high.",
            "Find your crew, sharpen your skills and enjoy a server that actually stays active. "
            "Come join the fun.",
        ),
    ],
}


def pick_default_bio(kind: str, name: str, avoid_what: str | None = None) -> tuple[str, str]:
    """Pick a random default bio for this server type, skipping the one currently in use."""
    options = DEFAULT_BIOS.get(kind) or DEFAULT_BIOS["clan"]
    filled = [(w.replace("{name}", name), y.replace("{name}", name)) for w, y in options]
    pool = [b for b in filled if b[0] != avoid_what] or filled
    return random.choice(pool)


INVITE_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/([A-Za-z0-9-]+)",
    re.I,
)


# --------------------------------------------------------------------------- storage
class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS alliances (
                owner_id   INTEGER PRIMARY KEY,
                code       TEXT NOT NULL UNIQUE,
                guild_id   INTEGER NOT NULL UNIQUE,
                name       TEXT NOT NULL,
                kind       TEXT NOT NULL DEFAULT 'clan',
                invite_url TEXT NOT NULL,
                members    INTEGER NOT NULL,
                online     INTEGER NOT NULL,
                bio_type   TEXT NOT NULL,
                bio_what   TEXT NOT NULL,
                bio_why    TEXT NOT NULL,
                icon_url   TEXT NOT NULL,
                channel_id INTEGER,
                message_id INTEGER,
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
            """
        )
        try:
            self.db.execute("ALTER TABLE alliances ADD COLUMN kind TEXT NOT NULL DEFAULT 'clan'")
        except sqlite3.OperationalError:
            pass
        for col in ("owner_name", "owner_username", "owner_avatar"):
            try:
                self.db.execute(f"ALTER TABLE alliances ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
            except sqlite3.OperationalError:
                pass
        self.db.commit()

    def by_owner(self, owner_id: int):
        return self.db.execute("SELECT * FROM alliances WHERE owner_id=?", (owner_id,)).fetchone()

    def by_guild(self, guild_id: int):
        return self.db.execute("SELECT * FROM alliances WHERE guild_id=?", (guild_id,)).fetchone()

    def by_code(self, code: str):
        code = re.sub(r"[^A-Za-z0-9]", "", code).upper()  # tolerate spaces / `backticks` when pasted
        return self.db.execute("SELECT * FROM alliances WHERE code=?", (code,)).fetchone()

    def by_message(self, message_id: int):
        return self.db.execute("SELECT * FROM alliances WHERE message_id=?", (message_id,)).fetchone()

    def all(self):
        return self.db.execute("SELECT guild_id, name, code FROM alliances ORDER BY name").fetchall()

    def code_taken(self, code: str) -> bool:
        return self.db.execute("SELECT 1 FROM alliances WHERE code=?", (code,)).fetchone() is not None

    def save(self, rec: dict):
        cols = ",".join(rec)
        marks = ",".join("?" for _ in rec)
        self.db.execute(f"INSERT OR REPLACE INTO alliances ({cols}) VALUES ({marks})", tuple(rec.values()))
        self.db.commit()

    def delete(self, owner_id: int):
        self.db.execute("DELETE FROM alliances WHERE owner_id=?", (owner_id,))
        self.db.commit()

    def get_meta(self, key: str):
        row = self.db.execute("SELECT v FROM meta WHERE k=?", (key,)).fetchone()
        return row["v"] if row else None

    def set_meta(self, key: str, value: str):
        self.db.execute("INSERT OR REPLACE INTO meta (k, v) VALUES (?, ?)", (key, value))
        self.db.commit()


store = Store(DB_PATH)


class Bot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=commands.when_mentioned, intents=discord.Intents.default())
        self.ready_once = False
        self.web_runner = None

    async def start_health_server(self):
        """Expose a lightweight HTTP endpoint for Render and Cron-job.org."""
        async def health(_request):
            return web.json_response({
                "status": "ok",
                "service": "URA Alliances",
                "discord_connected": self.is_ready(),
            })

        app = web.Application()
        app.router.add_get("/", health)
        app.router.add_get("/health", health)

        self.web_runner = web.AppRunner(app)
        await self.web_runner.setup()

        port = int(os.getenv("PORT", "10000"))
        site = web.TCPSite(self.web_runner, host="0.0.0.0", port=port)
        await site.start()
        print(f"HTTP health server listening on 0.0.0.0:{port}")

    async def setup_hook(self):
        await self.start_health_server()
        await load_handshake_emoji()
        self.add_view(build_hub())
        await sync_if_changed()

    async def close(self):
        if self.web_runner is not None:
            await self.web_runner.cleanup()
            self.web_runner = None
        await super().close()

    async def on_ready(self):
        print(f"Logged in as {self.user} ({self.user.id})")
        if not self.ready_once:
            self.ready_once = True
            try:
                await ensure_panel()
            except Exception as e:
                print(f"Could not refresh the panel: {e!r}")


bot = Bot()


# --------------------------------------------------------------------------- helpers
class Problem(Exception):
    """A user-facing validation error."""


def sep() -> discord.ui.Separator:
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def text(content: str) -> discord.ui.TextDisplay:
    return discord.ui.TextDisplay(content)


async def load_handshake_emoji():
    """Find (or upload) the custom handshake emoji and store it in the global `handshake`."""
    global handshake
    override = os.getenv("HANDSHAKE_EMOJI", "").strip()
    try:
        if override:
            handshake = discord.PartialEmoji.from_str(override)
            return
        for emoji in await bot.fetch_application_emojis():
            if emoji.name == HANDSHAKE_NAME:
                handshake = discord.PartialEmoji.from_str(str(emoji))
                return
        if os.path.exists(HANDSHAKE_FILE):
            with open(HANDSHAKE_FILE, "rb") as f:
                emoji = await bot.create_application_emoji(name=HANDSHAKE_NAME, image=f.read())
            handshake = discord.PartialEmoji.from_str(str(emoji))
        else:
            print(f"{HANDSHAKE_FILE} not found, using the default 🤝 emoji.")
    except Exception as e:
        print(f"Could not load the custom handshake emoji, using 🤝 instead: {e!r}")


def clean(value: str) -> str:
    return discord.utils.escape_mentions(discord.utils.escape_markdown(value.strip()))


def new_code() -> str:
    alphabet = string.ascii_uppercase + string.digits
    while True:
        code = "".join(random.choices(alphabet, k=5))
        if not store.code_taken(code):
            return code


async def sync_if_changed():
    """Only call Discord's sync endpoint when the command list actually changed."""
    signature = ",".join(sorted(c.qualified_name for c in bot.tree.get_commands()))
    # include option names so renamed options trigger a re-sync
    signature += "|" + ",".join(
        sorted(f"{c.qualified_name}:{p.name}" for c in bot.tree.get_commands() for p in c.parameters)
    )
    if store.get_meta("command_signature") != signature:
        await bot.tree.sync()
        store.set_meta("command_signature", signature)


def get_channel_id(key: str) -> int | None:
    value = store.get_meta(key)
    return int(value) if value else None


async def get_channel(channel_id: int):
    return bot.get_channel(channel_id) or await bot.fetch_channel(channel_id)


def can_post(channel: discord.abc.GuildChannel) -> bool:
    perms = channel.permissions_for(channel.guild.me)
    return perms.view_channel and perms.send_messages and perms.read_message_history


async def verify(link: str) -> dict:
    match = INVITE_RE.search(link)
    if not match:
        raise Problem("That doesn't look like a Discord invite link.")
    try:
        invite = await bot.fetch_invite(match.group(1), with_counts=True, with_expiration=True)
    except discord.NotFound:
        raise Problem("That invite is invalid or has expired. Make a never-expiring one and try again.")
    except discord.HTTPException:
        raise Problem("Couldn't check that invite right now. Try again in a moment.")
    if invite.guild is None:
        raise Problem("That invite doesn't lead to a server.")
    if invite.expires_at is not None:
        raise Problem("Your invite link expires. Create a never-expiring link and try again.")
    members = invite.approximate_member_count
    if not members:
        raise Problem("Couldn't read your server's member count from that invite. Try another link.")
    if members < MIN_MEMBERS:
        raise Problem(f"URA only allies with servers that have {MIN_MEMBERS}+ members. Your server shows {members}.")
    icon = invite.guild.icon
    return {
        "code": invite.code,
        "guild_id": invite.guild.id,
        "name": clean(invite.guild.name)[:80] or "Unnamed server",
        "members": members,
        "online": invite.approximate_presence_count or 0,
        "icon_url": icon.replace(size=256, static_format="png").url if (icon and SHOW_SERVER_ICON) else "",
    }


# --------------------------------------------------------------------------- views
def guide_button() -> discord.ui.Button:
    b = discord.ui.Button(style=discord.ButtonStyle.secondary, label="Guide", emoji="📖", custom_id="ura:guide")
    b.callback = on_guide
    return b


def build_hub() -> discord.ui.LayoutView:
    view = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container(accent_colour=ACCENT)
    c.add_item(discord.ui.Section(text("# Partnership Request"), accessory=guide_button()))
    c.add_item(
        text(
            "Wanna shake hands with a community like URA? We're a raiding community that "
            "backs its allies when a fight turns unfair, and we're always open to clans "
            "that fight the same way."
        )
    )
    c.add_item(
        text(
            "If you want to ally with URA, make sure your server has **50+ members** "
            "and is a **TSB related** server."
        )
    )
    c.add_item(sep())
    c.add_item(
        text(
            "## How can I obtain a Partnership?\n"
            "Press **Create Partnership**, paste your server link, and choose how your listing "
            "should read. Once you confirm the preview, your partnership goes live."
        )
    )
    c.add_item(
        text(
            "### Requirements\n"
            "> • A customized bio (or use our default one)\n"
            "> • A **never-expiring** server link\n"
            "> • A TSB related server"
        )
    )
    c.add_item(sep())
    create = discord.ui.Button(
        style=discord.ButtonStyle.secondary, label="Create Partnership", emoji=handshake, custom_id="ura:create"
    )
    edit = discord.ui.Button(
        style=discord.ButtonStyle.secondary, label="Edit My Partnership", emoji="🎨", custom_id="ura:edit"
    )
    create.callback = on_create
    edit.callback = on_edit
    c.add_item(discord.ui.ActionRow(create, edit))
    view.add_item(c)
    return view


def simple_view(message: str, *, accessory=None) -> discord.ui.LayoutView:
    view = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container(accent_colour=ACCENT)
    if accessory:
        c.add_item(discord.ui.Section(text(message), accessory=accessory))
    else:
        c.add_item(text(message))
    view.add_item(c)
    return view


def profile_card(rec: dict) -> list:
    """Profile-card style block for the representative (avatar, name, username, View Profile button)."""
    url = f"https://discord.com/users/{rec['owner_id']}"
    view_btn = discord.ui.Button(style=discord.ButtonStyle.link, label="View Profile", emoji="👤", url=url)
    name = rec.get("owner_name")
    if not name:  # older partnerships saved before this feature: refreshed on their next edit
        return [discord.ui.Section(text(f"**Representative**\n<@{rec['owner_id']}>"), accessory=view_btn)]
    body = text(f"-# Representative\n## {name}\n{rec.get('owner_username') or ''}")
    if rec.get("owner_avatar"):
        return [
            discord.ui.Section(body, accessory=discord.ui.Thumbnail(rec["owner_avatar"])),
            discord.ui.ActionRow(view_btn),
        ]
    return [discord.ui.Section(body, accessory=view_btn)]


def ally_view(rec: dict, *, timeout=None, top=(), bottom=()) -> discord.ui.LayoutView:
    view = discord.ui.LayoutView(timeout=timeout)
    for item in top:
        view.add_item(item)
    c = discord.ui.Container(accent_colour=ACCENT)
    head = text(
        f"-# {handshake} URA's New Alliance!\n## {rec['name']}\n"
        f"URA now stands beside **{rec['name']}**. Backup flows both ways from today."
    )
    details = text(
        f"**Type:** {rec['kind'].title()}\n"
        f"**Server ID:** `{rec['guild_id']}`\n"
        f"**Members:** `{rec['members']:,} • {rec['online']:,} online`\n"
        f"**Alliance ID:** `{rec['code']}`\n"
        f"**Allied since:** <t:{rec['created_at']}:D>"
    )
    if rec.get("icon_url"):
        c.add_item(discord.ui.Section(head, details, accessory=discord.ui.Thumbnail(rec["icon_url"])))
    else:
        c.add_item(head)
        c.add_item(details)
    c.add_item(sep())
    for item in profile_card(rec):
        c.add_item(item)
    c.add_item(sep())
    c.add_item(text(f"## What is {rec['name']}?\n{rec['bio_what']}"))
    c.add_item(sep())
    c.add_item(text(f"## ❓ Why Should You Join?\n{rec['bio_why']}"))
    c.add_item(sep())
    join = discord.ui.Button(
        style=discord.ButtonStyle.link, label="Click Here To Join", emoji="🔗", url=rec["invite_url"]
    )
    c.add_item(discord.ui.Section(text("## Join now !"), accessory=join))
    view.add_item(c)
    for item in bottom:
        view.add_item(item)
    return view


# --------------------------------------------------------------------------- posting
async def publish(rec: dict, editing: bool):
    """Post or update the partnership message. Returns the message (or partial message)."""
    no_pings = discord.AllowedMentions.none()
    view = ally_view(rec)
    if editing and rec.get("message_id") and rec.get("channel_id"):
        try:
            channel = await get_channel(rec["channel_id"])
            msg = channel.get_partial_message(rec["message_id"])
            await msg.edit(view=view, allowed_mentions=no_pings)
            return msg
        except (discord.NotFound, discord.Forbidden):
            pass
    channel_id = get_channel_id("alliance_channel_id")
    if not channel_id:
        raise Problem("The alliance channel isn't set up yet.")
    channel = await get_channel(channel_id)
    rec["channel_id"] = channel.id
    return await channel.send(view=view, allowed_mentions=no_pings)


async def post_panel(channel: discord.TextChannel):
    msg = await channel.send(view=build_hub())
    store.set_meta("request_channel_id", str(channel.id))
    store.set_meta("panel_channel_id", str(channel.id))
    store.set_meta("panel_message_id", str(msg.id))
    return msg


async def ensure_panel():
    channel_id = get_channel_id("request_channel_id")
    if not channel_id:
        return
    channel = await get_channel(channel_id)
    stored_msg = get_channel_id("panel_message_id")
    stored_ch = get_channel_id("panel_channel_id")
    if stored_msg and stored_ch == channel_id:
        try:
            # attachments=[] also clears any old banner file from a previous panel message
            await channel.get_partial_message(stored_msg).edit(view=build_hub(), attachments=[])
            return
        except discord.NotFound:
            pass
    await post_panel(channel)


# --------------------------------------------------------------------------- buttons
async def on_guide(interaction: discord.Interaction):
    await interaction.response.send_message(
        view=simple_view(
            "## 📖 Partnership guide\n"
            "**1.** Create a **never-expiring** invite for your server.\n"
            "**2.** Press **Create Partnership**, paste the link, and choose **Clan** or **Community**.\n"
            "**3.** Your server name and member count are read from the invite automatically.\n"
            "**4.** Pick **Default** and we write your bio, or **Customized** and you'll write your own next.\n"
            "**5.** Check the preview and post it. Your partnership goes live.\n"
            "**6.** Need changes? Press **Edit My Partnership**. To end it, use **/unally**."
        ),
        ephemeral=True,
    )


async def on_create(interaction: discord.Interaction):
    if not get_channel_id("alliance_channel_id"):
        return await interaction.response.send_message(
            "Partnerships aren't open yet. Staff still need to set the alliance channel.", ephemeral=True
        )
    if store.by_owner(interaction.user.id):
        return await interaction.response.send_message(
            "You already have a partnership with URA. Use **Edit My Partnership** to change it.", ephemeral=True
        )
    await interaction.response.send_modal(LinkModal())


async def on_edit(interaction: discord.Interaction):
    existing = store.by_owner(interaction.user.id)
    if not existing:
        return await interaction.response.send_message(
            "You don't have a partnership yet. Press **Create Partnership** first.", ephemeral=True
        )
    await interaction.response.send_modal(LinkModal(dict(existing)))


# --------------------------------------------------------------------------- modals
class LinkModal(discord.ui.Modal, title="Create Partnership"):
    invite = discord.ui.TextInput(
        label="Server link (never expiring)", placeholder="https://discord.gg/yourserver", max_length=100
    )
    kind = discord.ui.Label(
        text="Is your server a clan or a community?",
        component=discord.ui.Select(
            options=[
                discord.SelectOption(label="Clan", value="clan"),
                discord.SelectOption(label="Community", value="community"),
            ]
        ),
    )
    bio_style = discord.ui.Label(
        text="Bio style",
        component=discord.ui.Select(
            options=[
                discord.SelectOption(label="Default bio", value="default", description="We write it for you"),
                discord.SelectOption(label="Customized bio", value="custom", description="You'll write it next"),
            ]
        ),
    )

    def __init__(self, existing: dict | None = None):
        super().__init__()
        self.existing = existing
        if existing:
            self.title = "Edit Partnership"
            self.invite.default = existing["invite_url"]
            for o in self.kind.component.options:
                o.default = o.value == existing["kind"]
            for o in self.bio_style.component.options:
                o.default = o.value == existing["bio_type"]

    async def on_submit(self, interaction: discord.Interaction):
        kind = (self.kind.component.values or ["clan"])[0]
        style = (self.bio_style.component.values or ["default"])[0]
        await handle_link(interaction, self.existing, self.invite.value, kind, style)

    async def on_error(self, interaction: discord.Interaction, error: Exception):
        print(f"Modal error: {error!r}")
        send = interaction.followup.send if interaction.response.is_done() else interaction.response.send_message
        await send("Something went wrong. Try again.", ephemeral=True)


class BioModal(discord.ui.Modal, title="Customized bio"):
    what = discord.ui.TextInput(
        label="What is your server?",
        style=discord.TextStyle.paragraph,
        max_length=450,
        placeholder="Tell people who you are and what you do.",
    )
    why = discord.ui.TextInput(
        label="Why should people join?",
        style=discord.TextStyle.paragraph,
        max_length=450,
        placeholder="Give them a reason to join.",
    )

    def __init__(self, on_done, what: str = "", why: str = ""):
        super().__init__()
        self.on_done = on_done
        self.what.default = what or None
        self.why.default = why or None

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.on_done(
            interaction,
            discord.utils.escape_mentions(self.what.value.strip()),
            discord.utils.escape_mentions(self.why.value.strip()),
        )

    async def on_error(self, interaction: discord.Interaction, error: Exception):
        print(f"Bio modal error: {error!r}")
        send = interaction.followup.send if interaction.response.is_done() else interaction.response.send_message
        await send("Something went wrong. Try again.", ephemeral=True)


# --------------------------------------------------------------------------- flow
async def handle_link(interaction, existing, link, kind, style):
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        info = await verify(link)
        other = store.by_guild(info["guild_id"])
        if other and other["owner_id"] != interaction.user.id:
            raise Problem("That server already has a partnership with URA.")
    except Problem as problem:
        return await interaction.followup.send(f"❌ {problem}", ephemeral=True)

    if style == "default":
        what, why = pick_default_bio(kind, info["name"], avoid_what=existing["bio_what"] if existing else None)
        return await show_preview(interaction, existing, info, kind, style, what, why)

    old_what = existing["bio_what"] if existing and existing["bio_type"] == "custom" else ""
    old_why = existing["bio_why"] if existing and existing["bio_type"] == "custom" else ""

    async def bio_done(i, what, why):
        await show_preview(i, existing, info, kind, style, what, why)

    async def open_bio(i: discord.Interaction):
        await i.response.send_modal(BioModal(bio_done, old_what, old_why))

    write = discord.ui.Button(style=discord.ButtonStyle.secondary, label="Write my bio", emoji="✍️")
    write.callback = open_bio
    view = discord.ui.LayoutView(timeout=600)
    view.add_item(
        discord.ui.Container(
            text(f"### Link checked: **{info['name']}**\nNow write your customized bio."),
            discord.ui.ActionRow(write),
            accent_colour=ACCENT,
        )
    )
    await interaction.followup.send(view=view, ephemeral=True)


async def show_preview(interaction, existing, info, kind, style, what, why):
    rec = {
        "owner_id": interaction.user.id,
        "owner_name": clean(interaction.user.display_name)[:80],
        "owner_username": f"@{interaction.user.name}",
        "owner_avatar": interaction.user.display_avatar.replace(size=128, static_format="png").url,
        "code": existing["code"] if existing else new_code(),
        "guild_id": info["guild_id"],
        "name": info["name"],
        "kind": kind,
        "invite_url": f"https://discord.gg/{info['code']}",
        "members": info["members"],
        "online": info["online"],
        "bio_type": style,
        "bio_what": what,
        "bio_why": why,
        "icon_url": info["icon_url"],
        "channel_id": existing["channel_id"] if existing else None,
        "message_id": existing["message_id"] if existing else None,
        "created_at": existing["created_at"] if existing else int(time.time()),
    }

    async def confirm(i: discord.Interaction):
        await i.response.defer()
        try:
            msg = await publish(rec, editing=bool(existing))
        except Problem as problem:
            return await i.followup.send(f"❌ {problem}", ephemeral=True)
        except discord.HTTPException:
            return await i.followup.send(
                "❌ Couldn't post the partnership. Tell a staff member to check the alliance channel.", ephemeral=True
            )
        rec["message_id"] = msg.id
        store.save(rec)
        open_btn = discord.ui.Button(style=discord.ButtonStyle.link, label="View my partnership", url=msg.jump_url)
        await i.edit_original_response(
            view=simple_view(
                "✅ Partnership updated." if existing else "✅ Your partnership is live.", accessory=open_btn
            )
        )

    async def cancel(i: discord.Interaction):
        await i.response.edit_message(view=simple_view("Cancelled. Nothing was posted."))

    ok = discord.ui.Button(style=discord.ButtonStyle.success, label="Post partnership", emoji="✅")
    no = discord.ui.Button(style=discord.ButtonStyle.secondary, label="Cancel")
    ok.callback, no.callback = confirm, cancel
    notice = discord.ui.Container(
        text("### 👀 Preview\nThis is how your partnership will be announced."),
        accent_colour=ACCENT,
    )
    view = ally_view(rec, timeout=600, top=[notice], bottom=[discord.ui.ActionRow(ok, no)])
    await interaction.followup.send(view=view, ephemeral=True)


# --------------------------------------------------------------------------- commands
def is_staff(interaction: discord.Interaction) -> bool:
    return interaction.user.guild_permissions.manage_guild


@bot.tree.command(name="request-channel", description="Set the channel for the Partnership Request panel.")
@app_commands.default_permissions(manage_guild=True)
@app_commands.guild_only()
@app_commands.describe(channel="Where members press Create Partnership")
async def request_channel_cmd(interaction: discord.Interaction, channel: discord.TextChannel):
    if not (is_staff(interaction) or await bot.is_owner(interaction.user)):
        return await interaction.response.send_message("You need Manage Server for this.", ephemeral=True)
    if not can_post(channel):
        return await interaction.response.send_message(
            f"I can't post in {channel.mention}. Give me View Channel, Send Messages and Read Message History there.",
            ephemeral=True,
        )
    await interaction.response.defer(ephemeral=True)
    old_ch, old_msg = get_channel_id("panel_channel_id"), get_channel_id("panel_message_id")
    if old_ch and old_msg:
        try:
            await (await get_channel(old_ch)).get_partial_message(old_msg).delete()
        except discord.HTTPException:
            pass
    try:
        msg = await post_panel(channel)
    except discord.Forbidden:
        return await interaction.followup.send(
            f"❌ Discord blocked me from posting in {channel.mention}. Check my channel permissions "
            "(View Channel, Send Messages, Read Message History) and that no channel override denies them.",
            ephemeral=True,
        )
    except discord.HTTPException as e:
        print(f"Panel post failed: {e!r}")
        return await interaction.followup.send(f"❌ Couldn't post the panel: `{e.text or e}`", ephemeral=True)
    except Exception as e:
        print(f"Panel post failed: {e!r}")
        return await interaction.followup.send(f"❌ Unexpected error: `{e!r}`", ephemeral=True)
    await interaction.followup.send(f"Panel posted in {channel.mention}. [Open it]({msg.jump_url})", ephemeral=True)


@bot.tree.command(name="alliance-channel", description="Set the channel where partnerships are posted.")
@app_commands.default_permissions(manage_guild=True)
@app_commands.guild_only()
@app_commands.describe(channel="Where finished partnerships are announced")
async def alliance_channel_cmd(interaction: discord.Interaction, channel: discord.TextChannel):
    if not (is_staff(interaction) or await bot.is_owner(interaction.user)):
        return await interaction.response.send_message("You need Manage Server for this.", ephemeral=True)
    if not can_post(channel):
        return await interaction.response.send_message(
            f"I can't post in {channel.mention}. Give me View Channel, Send Messages and Read Message History there.",
            ephemeral=True,
        )
    store.set_meta("alliance_channel_id", str(channel.id))
    await interaction.response.send_message(f"New partnerships will be posted in {channel.mention}.", ephemeral=True)


async def allied_autocomplete(interaction: discord.Interaction, current: str):
    if not (is_staff(interaction) or await bot.is_owner(interaction.user)):
        return []
    cur = current.lower()
    return [
        app_commands.Choice(name=f"{r['name'][:70]} ({r['code']})", value=r["code"])
        for r in store.all()
        if cur in r["name"].lower() or cur in r["code"].lower()
    ][:25]


@bot.tree.command(name="unally", description="Cancel a partnership using its Alliance ID.")
@app_commands.guild_only()
@app_commands.describe(code="Alliance ID shown on the partnership post. Leave empty to cancel your own.")
@app_commands.autocomplete(code=allied_autocomplete)
async def unally_cmd(interaction: discord.Interaction, code: str | None = None):
    can_manage = is_staff(interaction) or await bot.is_owner(interaction.user)
    if code:
        rec = store.by_code(code)
        if not rec:
            return await interaction.response.send_message(
                "No partnership found with that Alliance ID. Copy it from the partnership post.", ephemeral=True
            )
        if not can_manage and rec["owner_id"] != interaction.user.id:
            return await interaction.response.send_message(
                "You can only cancel your own partnership. Staff (Manage Server) can cancel any.", ephemeral=True
            )
    else:
        rec = store.by_owner(interaction.user.id)
        if not rec:
            return await interaction.response.send_message("No partnership found.", ephemeral=True)

    async def yes(i: discord.Interaction):
        await i.response.defer()
        try:
            channel = await get_channel(rec["channel_id"])
            await channel.get_partial_message(rec["message_id"]).delete()
        except (discord.HTTPException, TypeError):
            pass
        store.delete(rec["owner_id"])
        await i.edit_original_response(view=simple_view(f"Partnership with **{rec['name']}** cancelled."))

    async def no(i: discord.Interaction):
        await i.response.edit_message(view=simple_view("Kept. Nothing changed."))

    y = discord.ui.Button(style=discord.ButtonStyle.danger, label="Yes, cancel it")
    n = discord.ui.Button(style=discord.ButtonStyle.secondary, label="Keep it")
    y.callback, n.callback = yes, no
    view = discord.ui.LayoutView(timeout=120)
    view.add_item(
        discord.ui.Container(
            text(f"### Cancel this partnership?\nThis removes the partnership with **{rec['name']}**."),
            discord.ui.ActionRow(y, n),
            accent_colour=ACCENT,
        )
    )
    await interaction.response.send_message(view=view, ephemeral=True)


@bot.tree.error
async def on_tree_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    print(f"Command error: {error!r}")
    send = interaction.followup.send if interaction.response.is_done() else interaction.response.send_message
    try:
        await send("Something went wrong running that command.", ephemeral=True)
    except discord.HTTPException:
        pass


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Set DISCORD_TOKEN in your .env file.")
    try:
        bot.run(TOKEN)
    except discord.HTTPException as e:
        if e.status == 429 or "1015" in str(e):
            print("Rate limited by Discord (Cloudflare 1015). Sleeping 30 minutes before exiting.")
            time.sleep(1800)
        raise
