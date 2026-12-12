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
