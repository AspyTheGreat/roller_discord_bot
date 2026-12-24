# NAT1 Dice presence trial

**Vercel continues to handle slash commands.** This Python worker signs in to Discord's Gateway as the same bot, sets its activity to **Playing The Dawn Cataclysm**, and listens for the direct-mention Easter egg below. Its online indicator reflects the Gateway connection. Check `/roll` separately to confirm that Vercel is responding.

Keep your current Discord Interactions Endpoint URL, app installation and Vercel settings. There is no need to run `bot.py` or `register.py` for this trial.

## The Purpose of nat1Dice

In a server channel, directly mention the bot and ask `@nat1Dice What is your purpose?`. The worker replies with `To roll dice` and the bundled `assets/purpose.gif` in one message. If the GIF is missing, the worker logs a warning and replies with the text alone.

Grant the bot **View Channel**, **Send Messages**, and **Attach Files** in channels where it should answer. For threads, grant **Send Messages in Threads**. [Discord permissions](https://docs.discord.com/developers/topics/permissions)

The worker uses the `guilds` and `guild_messages` Gateway intents. Leave **Message Content Intent** and **Server Members Intent** off. Discord supplies message text when the app is directly mentioned. [Discord Gateway intents](https://docs.discord.com/developers/events/gateway#message-content-intent)

## Try it on Windows first

1. Extract the ZIP into your dice repo. The new `presence` folder should be beside `app.py`. The ZIP contains only this folder.
2. Double-click `presence\try-presence.cmd`. It sets up a Python environment inside the new folder and starts the worker. Use Python 3.12 or 3.14.
3. The trial reads `DISCORD_TOKEN` from your current environment or your existing repo-root `.env`. If both are missing, type the same bot's token into the hidden prompt on your computer. The prompt does not save it. Never send a token in chat or commit it.
4. Wait for **Presence connected as** and check the bot name. In Discord, open its profile, try `/roll dice:d1` and `/stats`, then directly mention the bot and ask `What is your purpose?`. Expect 1, six ability scores, and a separate reply with the GIF.
5. Press Ctrl+C to stop the trial. The indicator may take a moment to update. Repeat `/roll dice:d1` to confirm Vercel still answers.

If the original repo's virtual environment already has the local bot dependencies, you can skip the launcher and run this from the repo root in PowerShell.

```powershell
.\.venv\Scripts\python.exe .\presence\worker.py --trial
```

## Keep it online after your PC shuts down

Stop the local trial before starting the hosted worker. Use the [Northflank Sandbox plan](https://northflank.com/pricing) for this experiment. Northflank asks for a valid payment method for verification. Stay within the included allowance. If offered a paid plan, you can leave the local trial as your only presence service.

### Put the folder on GitHub

Use the existing repository. A separate trial branch leaves the production branch unchanged. If Vercel builds branch previews, it may build a preview for this branch. Keep Discord pointed at your existing production URL.

From the repo root with a clean working tree apart from this new folder, run

```powershell
git switch -c presence-trial
git add -- presence
git diff --cached --name-only
```

Check that only the new presence files are staged, with no credentials or virtual environment. Then run

```powershell
git commit -m "Add standalone Discord presence worker" --only -- presence
git push -u origin presence-trial
```

### Configure Northflank

1. Open the [Northflank dashboard](https://app.northflank.com/), choose the free **Sandbox** plan and create or open a project. Create a **Service** and choose **Combined service**. Grant access to your dice repository.
2. Use these settings. Both paths are relative to the Git repository root.

| Setting | Value |
| --- | --- |
| Service name | `nat1-presence` |
| Repository | Your existing dice bot repo |
| Branch | `presence-trial` |
| Build method | Dockerfile |
| Dockerfile path | `/presence/Dockerfile` |
| Build context | `/presence` |
| Runtime command | Use the image default |
| Instances | 1, on the included Sandbox plan |
| Ports and HTTP health checks | None |
| Runtime variable | `DISCORD_TOKEN` with the existing Discord bot token |
| Optional runtime variable | `PRESENCE_ACTIVITY` with the game title only. Default is `The Dawn Cataclysm`. Set an empty string for just the green dot. |

3. Set the token under **runtime variables** for this service only. Keep it out of build arguments, the Dockerfile, Git and Vercel. The worker has the privileges of your existing bot. Only deploy a branch you trust.
4. Create the service. Check the runtime logs for **Presence connected as**. With your local terminal closed, check the bot profile, try a slash command, and ask the purpose question. The `/presence` Docker build includes the GIF.
5. For rollback, pause this Northflank service to scale it to zero. Your slash commands continue on Vercel. To end the experiment permanently, remove the service and its saved token.

## Troubleshooting

- **No HTTP endpoint reported** means Discord did not report an endpoint for that application. Verify the bot identity and existing Discord application settings. Leave the working production endpoint in place.
- **Login failed** means the bot token was rejected. Use the current bot token for the same application, without a `Bot ` prefix. An application ID, public key or client secret will not work.
- **Offline or missing activity**. Confirm that the runtime logs show the intended bot, that one instance is running and that the activity is visible on the bot's profile. Stop other Gateway clients for the same bot before testing.
- **Rolls fail while the green dot is visible**. Check the Vercel logs and Discord endpoint. The worker neither receives nor answers these requests.

## Verification for Codex

From the repo root, use an environment with `presence/requirements.txt` installed. Run `python -m unittest discover -s presence -v`. The worker tests use synthetic credentials and mocked Discord messages. Run the original application's suite separately using its local requirements. Preserve the current Vercel handler, command registration and endpoint. Never open real secrets to run the tests.

[Northflank service setup](https://northflank.com/docs/v1/application/getting-started/build-and-deploy-your-code) · [Runtime variables](https://northflank.com/docs/v1/application/run/inject-runtime-variables) · [Discord Gateway](https://docs.discord.com/developers/events/gateway) · [Discord interactions](https://docs.discord.com/developers/interactions/overview)
