# Discord dice roller

Seven slash commands for one Discord server. The bot uses Python and discord.py. It connects to Discord over the Gateway, so you can run it from your PC without a public web server. Each result identifies the player, shows the dice and crosses out discarded values.

## 1. Set up the project

Extract the ZIP directly into your empty repository. You should see `bot.py` and `requirements.txt` at the root. Use Python 3.12, 3.13 or 3.14. The offline tests work before you have a Discord account or bot token.

On Windows, open PowerShell in the repo. These commands work without activating a script.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

On macOS or Linux, use the following commands and open `.env` in your editor.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
test -f .env || cp .env.example .env
```

### Optional Codex setup prompt

If you want Codex to do the setup, paste this into Codex after extracting the ZIP.

> Read AGENTS.md and README.md. Set up a local Python virtual environment in .venv, install requirements.txt, and run all the offline tests. Fix any setup problems and rerun the tests. Check that Git ignores .env without looking at its contents. If .env is missing, copy .env.example to .env. Leave bot startup to me. Tell me which commands to run next on Windows.

## 2. Create and invite the bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications). Select **New Application**. Give the bot a name, for example **NAT1 Dice**. Use a dedicated app because startup sync replaces this app's command list for the selected server.
2. Open **Installation**. Enable **Guild Install** and select **Discord Provided Link**. In **Default Install Settings** under **Guild Install**, add the scopes `bot` and `applications.commands`. Select **View Channels** and **Send Messages**. Save your changes. You can restrict access to your dice channel with channel permissions.
3. Open the **Install Link**, select **Add to Server**, choose your server and authorize it. The person installing it needs the **Manage Server** permission.
4. Keep **Interactions Endpoint URL** empty. Leave privileged intents off. The bot has no need for Administrator, Message Content, or member access.
5. Open **Bot** and use **Reset Token** to generate the new bot's token. Paste it directly into your local `.env` after `DISCORD_TOKEN=`. Never share it in chat, with Codex, in screenshots or in Git. If it leaks, reset the token and update your local copy.
6. In the Discord desktop app, go to **User Settings > Advanced** and enable **Developer Mode**. Right-click your server icon and choose **Copy Server ID**. Paste that number after `DISCORD_GUILD_ID=`. Save the file.

Your `.env` should follow this pattern. Replace both placeholders. Use the server ID from Discord and the raw token from the Bot page.

```dotenv
DISCORD_TOKEN=your_bot_token_here
DISCORD_GUILD_ID=your_numeric_server_id_here
```

## 3. Start the bot

From your repo on Windows, run

```powershell
.\.venv\Scripts\python.exe bot.py
```

On macOS or Linux, run `.venv/bin/python bot.py`. Wait for **Synced 7 commands** and **Ready**. Open the server and type `/help`. Select this bot's command from Discord's list. Choose the named fields in Discord's slash command menu. You can enter any valid dice expression, even one missing from the suggestions.

Keep the process running while you play. Press Ctrl+C to stop. For continuous uptime, run one copy on an always-on machine or background worker using `python bot.py` after installing the requirements. Configure the two environment variables in the host's secret settings. A sleeping PC disconnects the bot.

## 4. Try a few rolls

| Example | What happens |
| --- | --- |
| `/roll` | Rolls one d20. |
| `/roll dice:d37` | Rolls any size from d1 to d100. A d1 always rolls 1. |
| `/roll dice:2d6+1d4-2 times:3 label:Damage` | Shows three independent totals and their dice. |
| `/roll dice:4d6dl1` | Rolls one ability score. |
| `/stats` | Rolls six unassigned scores. Shows the original rolls, modifiers, sorted scores and overall total. |
| `/check modifier:5 mode:advantage dc:15 label:Perception` | Keeps the higher d20, adds 5 once, and checks whether the total reaches 15. |
| `/attack modifier:7 mode:disadvantage ac:16` | Keeps the lower d20, then resolves the attack. Use `/roll` separately for damage. |
| `/initiative modifier:3 label:Goblin private:True` | Shows an individual initiative roll only to the caller. |
| `/coin` | Returns heads or tails. |
| `/help` | Shows a private reference in Discord. |

All roll commands default to public. Choose `private:True` to show the result only to yourself. Input errors are private. The bot does not store roll history or track a turn order.

### How to read the results

If a group rolls **6, 2, 2, 5**, the bot drops just one of the two lowest dice. The score is **13**, with an ability modifier of **+1**. Each of the six groups in `/stats` is independent.

| Notation | Rule |
| --- | --- |
| `kh1` and `kl1` | Keep the highest or lowest die. For example, `2d20kh1` rolls with advantage. |
| `dh1` and `dl1` | Drop the highest or lowest die. `4d6dl1` is equivalent to `4d6kh3`. |
| `d%` | Another way to write `d100`. |
| `+` and `-` | Add or subtract dice groups and whole numbers up to 9999 each. |

For checks, the total must meet or exceed the DC. For attacks, a kept natural 1 misses and a kept natural 20 scores a critical hit. Otherwise the total must meet or exceed the AC. Omitting DC or AC lets the DM resolve the roll.

A request may contain up to 100 dice across all repeats, 10 repeats, eight terms and 100 characters. A keep or drop rule must leave at least one die. Additions and subtractions are supported. Multiplication and parentheses are outside this grammar.

## First live test and troubleshooting

- Try `/roll dice:d1` and expect **1**. Then try `/stats` and look for six rows, each with a single crossed-out die.
- Try `/roll dice:d101`. Only you should see a helpful error.
- If commands are missing, check the startup log for the correct server ID. Verify the install scopes and the channel's **Use Application Commands** permission for players. Restart Discord after the bot has synced.
- If Discord reports the app did not respond, confirm the process is still running, the PC is awake and the Interactions Endpoint URL is empty.
- If login fails, check the token on the Bot page. Settings already present in the process environment take precedence over `.env`.

## Extending the bot with Codex

Here is an optional next task for a campaign with recurring attacks.

> Add personal dice presets with /preset save, /preset roll, /preset list and /preset delete. Scope each preset to the current server and player. Use SQLite, keep the database out of Git and reuse the dice engine and private option. Validate formulas without rolling when saving. Add tests for invalid formulas, ownership, duplicate names and persistence. Update /help and README.md, then run all offline tests.

## References

- [Discord app creation and installation](https://docs.discord.com/developers/quick-start/getting-started)
- [Discord server IDs](https://support.discord.com/hc/en-us/articles/206346498-Where-can-I-find-my-User-Server-Message-ID)
- [Discord Gateway and HTTP interactions](https://docs.discord.com/developers/interactions/receiving-and-responding)
- [discord.py application commands](https://discordpy.readthedocs.io/en/stable/interactions/api.html)
