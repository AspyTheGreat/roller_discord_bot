# Discord dice roller

Use Python 3.12 or 3.14. Install `requirements-local.txt` for local development and `requirements.txt` for Vercel. Run `python -m unittest discover -s tests -v` for the full offline suite and `python -m unittest tests.test_web tests.test_dice` for the deployed dependency set.

- `app.py` is the Flask entry point on Vercel. Verify every interaction, including validation pings, using PyNaCl and the unmodified request body. Keep server filtering on commands and autocomplete. Never log raw interactions, private replies or tokens.
- `bot.py` defines slash command metadata and supports local Gateway mode. `register.py` uses login to sync those definitions once. Running either script with live credentials replaces this app's commands in the configured server.
- `messages.py` is shared by both delivery modes. Preserve private flags, disable mentions and keep input errors private. Update the help text, README and tests when changing commands.
- `dice.py` contains the bounded dice grammar and randomness. Validate the full expression before rolling. Never run player input as code. For `/stats` roll six independent sets of four d6 and drop exactly one lowest die per set, including ties.
- Keep `DISCORD_TOKEN` local. Use only `DISCORD_PUBLIC_KEY` and `DISCORD_GUILD_ID` for the Vercel endpoint. Keep `.env` out of version control. Never print, request or inspect live credentials.
