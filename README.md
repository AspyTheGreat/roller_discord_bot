# Discord dice roller on Vercel

Run the seven slash commands on Vercel Hobby for a personal server. Discord sends a signed request for each command. The app calculates the roll and returns it directly. Players can use it with your PC switched off. No database, custom domain or scheduled pings are needed.

This is a complete version of the project. It includes the original local Gateway option. **If your server already has the current command options, skip registration and go straight to step 2.** Run registration again to add the `/stats` filters to an existing installation. Keep the existing Discord application and server.

## 1. First installation only

1. In the [Discord Developer Portal](https://discord.com/developers/applications), create an application for your dice roller. Under **Installation**, enable **Guild Install** and select **Discord Provided Link**. Set the scopes to `applications.commands` and `bot`. Select **View Channels** and **Send Messages**. Leave privileged intents off.
2. Open the install link and authorize the app on the server you manage.
3. In the Discord desktop app, enable **User Settings > Advanced > Developer Mode**. Right-click the server icon and choose **Copy Server ID**. This number is the guild ID.
4. Extract this project to your repo. Open PowerShell in the directory containing `app.py`. Use Python 3.12 or 3.14 for these steps.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-local.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

5. In the local `.env` file, set `DISCORD_GUILD_ID` to your server ID. Set `DISCORD_TOKEN` to your bot token. A new bot can generate one with **Bot > Reset Token**. Keep the token private and out of Git, chat and Vercel.
6. Register the commands from PowerShell. This sync replaces the command list for this one application in this one server. Use a dedicated dice application. Other apps are unaffected.

```powershell
.\.venv\Scripts\python.exe register.py
```

Wait for **Synced 7 commands**. The script exits on its own. Rerun it only if you change the slash command names, descriptions, choices or options. A Discord library warning about an endpoint URL is expected after switching to HTTP delivery.

## 2. Deploy on Vercel

1. Use this ZIP as your repo's contents. If you customized the previous code, extract to a separate directory and merge changes with Codex. Retain your existing local `.env` and `.git` directory. Verify `git check-ignore .env` prints `.env` and that `git ls-files .env` prints nothing.
2. Push the source files to a personal Git repository. Open [Vercel New Project](https://vercel.com/new) on your Hobby account and import that repository.
3. Set the root directory to the folder containing `app.py` and `requirements.txt`. Use the **Flask** preset. Leave build command and output directory at their defaults.
4. Add these two environment variables for **Production** before deploying.

| Variable | Value |
| --- | --- |
| `DISCORD_PUBLIC_KEY` | Your application's **General Information > Public Key** in the Discord Developer Portal. Copy the 64 hex characters. |
| `DISCORD_GUILD_ID` | Your numeric Discord server ID from **Copy Server ID**. |

5. Deploy. Open the stable **Production** domain, for example `https://your-project.vercel.app/`. The response should contain `"status":"ready"`. This checks configuration shape only. Discord verifies the actual key in step 3. The endpoint must be publicly reachable without a Vercel login.
6. If you change a Vercel environment variable, redeploy before testing again.

The hosted code uses `requirements.txt`. Local tests and registration use `requirements-local.txt`. The web app does not need your bot token or client secret.

## 3. Switch Discord to the hosted endpoint

1. Stop any local `bot.py` process with Ctrl+C.
2. Open **General Information** for the same application in the [Discord Developer Portal](https://discord.com/developers/applications).
3. In **Interactions Endpoint URL**, enter your actual production domain with `/api/discord` appended. For example, `https://your-project.vercel.app/api/discord`. Save changes. Discord sends a signed validation ping. Use the exact path without a trailing slash.
4. With the local bot stopped, try `/roll dice:d1`. Expect a result of **1**. Try `/stats` for six rows and `/roll dice:d101` for a private validation error. Try `/roll dice:d20 private:True` and check that only you can see it.

This delivery method serves slash commands without maintaining a Gateway presence. The app can appear offline in Discord's member list. Test a command to check availability.

The optional Northflank worker supplies the online indicator and answers the direct-mention purpose question. [Presence worker setup](presence/README.md#the-purpose-of-nat1dice)

### Troubleshooting and rollback

- **Discord cannot verify the URL**. Open the production root in a private browser window. A login page means Discord cannot access the URL. A 503 means a required setting is missing or malformed. Verify the Public Key came from the same app, check for typos, redeploy and save the URL again. Visiting `/api/discord` with a browser sends a GET and normally gives 405. Only signed POST requests are accepted there.
- **Commands missing**. Verify the server installation, the player's Use Application Commands permission and the server ID. Run the registration step once if the commands have never been created.
- **Commands time out**. Discord expects an initial reply within three seconds. Check Vercel function logs for startup delays, errors and usage limits. Avoid logging interaction bodies or tokens.
- **Return to local mode**. Clear the Interactions Endpoint URL in Discord, save, then run `.\.venv\Scripts\python.exe bot.py` with local dependencies and `.env` configured. Local mode needs your PC to remain on. Only one delivery method is active at a time.

## Commands

| Example | What happens |
| --- | --- |
| `/roll` | Rolls one d20. |
| `/roll dice:d37` | Rolls any size from d1 to d100. A d1 always rolls 1. |
| `/roll dice:2d6+1d4-2 times:3 label:Damage` | Shows three independent totals and their dice. |
| `/roll dice:4d6dl1` | Rolls one ability score. |
| `/stats` | Rolls six unassigned scores. Shows the original rolls, modifiers, sorted scores and overall total. |
| `/stats higher_than:75` | Rerolls all six scores until their total is greater than 75. |
| `/stats lower_than:65` | Rerolls all six scores until their total is less than 65. |
| `/check modifier:5 mode:advantage dc:15 label:Perception` | Keeps the higher d20, adds 5 once, and checks whether the total reaches 15. |
| `/attack modifier:7 mode:disadvantage ac:16` | Keeps the lower d20, then resolves the attack. Use `/roll` separately for damage. |
| `/initiative modifier:3 label:Goblin private:True` | Shows an individual initiative roll only to the caller. |
| `/coin` | Returns heads or tails. |
| `/help` | Shows a private reference in Discord. |

All roll commands default to public. Choose `private:True` to show the result only to yourself. Input errors are private. The bot does not store roll history or track a turn order.

### How to read the results

If a group rolls **6, 2, 2, 5**, the bot drops just one of the two lowest dice. The score is **13**, with an ability modifier of **+1**. Each of the six groups in `/stats` is independent.

Choose one total filter per `/stats` request. The total ranges from 18 to 108, and a total equal to your target triggers another reroll. The result shows the number of full sets rolled, including the successful one. A request that reaches 1,000 tries without a match returns a private message.

| Notation | Rule |
| --- | --- |
| `kh1` and `kl1` | Keep the highest or lowest die. For example, `2d20kh1` rolls with advantage. |
| `dh1` and `dl1` | Drop the highest or lowest die. `4d6dl1` is equivalent to `4d6kh3`. |
| `d%` | Another way to write `d100`. |
| `+` and `-` | Add or subtract dice groups and whole numbers up to 9999 each. |

For checks, the total must meet or exceed the DC. For attacks, a kept natural 1 misses and a kept natural 20 scores a critical hit. Otherwise the total must meet or exceed the AC. Omitting DC or AC lets the DM resolve the roll.

A request may contain up to 100 dice across all repeats, 10 repeats, eight terms and 100 characters. A keep or drop rule must leave at least one die. Additions and subtractions are supported. Multiplication and parentheses are outside this grammar.

## Working with Codex

> Read AGENTS.md and README.md. Set up a local virtual environment, install requirements-local.txt and run all offline tests. Review the Vercel file layout and Git exclusions. Preserve my local work. Leave credentials, publishing and Discord command registration to me.

## References

- [Vercel Hobby allowances](https://vercel.com/docs/plans/hobby)
- [Flask on Vercel](https://vercel.com/docs/frameworks/backend/flask)
- [Receiving signed Discord interactions](https://docs.discord.com/developers/interactions/overview)
- [Discord responses and time limits](https://docs.discord.com/developers/interactions/receiving-and-responding)
- [Server command registration](https://docs.discord.com/developers/interactions/application-commands)
