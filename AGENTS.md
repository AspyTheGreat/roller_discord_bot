# Working on the Discord dice roller

This project serves one Discord server. Use Python 3.12 through 3.14 and the dependencies in `requirements.txt`. Keep the slash commands usable without privileged intents.

- Keep dice parsing and randomness in `dice.py`, response formatting in `messages.py` and Discord callbacks in `bot.py`.
- Never evaluate player input as Python. Validate all terms and the total dice budget before drawing any numbers.
- Preserve the default `/stats` rule of six independent groups of four d6, dropping exactly one lowest die per group. Track tied dice by index.
- Keep replies to invalid inputs private. Preserve the private flag and disable mentions in messages that include user input.
- Keep tokens in local environment variables or `.env`. Never inspect, print, commit or request real credentials. Use `.env.example` for configuration documentation.
- Run `python -m unittest discover -s tests -v` from the repo root in the virtual environment. On Windows use `.\.venv\Scripts\python.exe` directly. The tests mock Discord and need no network or token.
- For new commands, update `/help`, the README and offline tests. Starting `bot.py` with live credentials syncs this application's server commands.
