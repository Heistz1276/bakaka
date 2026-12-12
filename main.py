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
