# Relay

Relay is a Discord music bot. It plays songs artists released for free on Internet Archive netlabels, and direct audio links you have rights to play. It does **not** stream YouTube, Spotify, Apple Music, Tidal, or SoundCloud. Those services do not allow bots to play their catalogs.

Slash commands:

| Command | What it does |
| --- | --- |
| `/play` | Search a title, or paste a direct audio link. Starts playback, or adds to the queue if something is already playing. |
| `/pause` | Pause without losing your place. |
| `/resume` | Continue a paused song. |
| `/skip` | Skip to the next queued song. |
| `/stop` | Stop, clear the queue, and leave the voice channel. |
| `/queue` | Show the current song and what is waiting. |
| `/volume` | Set loudness from 1 to 100. |
| `/loop` | Cycle `off` → `song` → `queue`, or set one of those modes. |
| `/nowplaying` | Title, artist, length, progress, requester, loop, and volume. |

When a song ends, Relay plays the next one. Looping changes that: `song` repeats the current track, `queue` sends the finished track to the back of the line. If the queue stays empty for three minutes, Relay leaves the voice channel.

The bot's Discord status is **Listening to the queue · /play**.

## What you need

- A computer that can stay on while the bot runs (your own PC is fine for learning)
- Python 3.10 or newer
- FFmpeg
- A Discord account
- A Discord server where you have permission to add a bot

You do not need to know Discord's API. Follow the steps in order.

## 1. Create the Discord application

1. Open [the Discord Developer Portal](https://discord.com/developers/applications) and sign in.
2. Click **New Application**. Name it `Relay`. Accept the developer terms.
3. Open the **Bot** page in the left sidebar.
4. Click **Reset Token**, then **Copy**. Discord shows this token only once.
5. Leave **Message Content Intent** turned off. Relay uses slash commands and does not read the text of messages.

### Keep the token secret

The token is the bot's password.

- Do not paste it into source code.
- Do not send it in chat, email, or a screenshot.
- Do not commit the `.env` file.

If you think someone else saw it, open the Bot page, reset the token, and update your `.env` file. The Python code only reads the token from the environment. It never prints it.

## 2. Invite the bot

1. In the Developer Portal, open **OAuth2 → URL Generator**.
2. Scopes: check **bot** and **applications.commands**.
3. Bot permissions: check **Connect** and **Speak**.
4. Copy the generated URL, open it in your browser, choose your server, and click Authorize.

Relay should appear in the member list as offline until you run it.

## 3. Install FFmpeg

FFmpeg turns an audio file into the stream Discord plays. After installing, **close and reopen** your terminal, then check:

```bash
ffmpeg -version
```

You want a version number, not "command not found".

- **Windows:** download a release build from [ffmpeg.org](https://ffmpeg.org/download.html), unzip it, and add the `bin` folder to your PATH. A new terminal is required before `ffmpeg` is found.
- **macOS:** `brew install ffmpeg` (install [Homebrew](https://brew.sh) first if you need it).
- **Linux (Debian/Ubuntu):** `sudo apt update` then `sudo apt install ffmpeg`.

## 4. Install Python packages

In a terminal, go into this folder (the one that contains `requirements.txt`).

Check Python:

```bash
python --version
```

If that fails, try `python3 --version`. Install Python 3.10+ from [python.org](https://www.python.org/downloads/) if you need it. On Windows, turn on **Add python.exe to PATH** in the installer.

Create a virtual environment so the packages stay inside this project:

```bash
python -m venv .venv
```

Turn it on:

- Windows: `.venv\Scripts\activate`
- macOS and Linux: `source .venv/bin/activate`

Install the libraries:

```bash
pip install -r requirements.txt
```

`requirements.txt` installs:

- `discord.py` — Discord slash commands and voice
- `PyNaCl` — voice encryption Discord requires
- `python-dotenv` — loads your `.env` file
- `aiohttp` — looks up recordings

## 5. Configure environment variables

Environment variables are settings that live **outside** the program. That is how the token stays out of the code.

1. Copy `.env.example` to a new file named `.env` in this same folder.
2. Open `.env` in a text editor.
3. Paste your token after the equals sign. No quotes. No spaces.

```env
DISCORD_TOKEN=paste-your-token-here
DISCORD_GUILD_ID=
```

| Variable | Required | Meaning |
| --- | --- | --- |
| `DISCORD_TOKEN` | Yes | The bot token from the Developer Portal. If it is missing or still the example text, Relay stops before connecting. |
| `DISCORD_GUILD_ID` | No | Your server's numeric id. With it set, slash commands show up in that server immediately. Without it, commands are published globally and Discord can take up to an hour. |

To copy a server id: Discord → User Settings → Advanced → turn on **Developer Mode**. Then right-click your server icon and choose **Copy Server ID**.

`.gitignore` already ignores `.env`. Do not remove that line.

## 6. Run the bot

From this folder, with the virtual environment still active:

```bash
python -m bot
```

A successful start looks like:

```text
INFO relay: Synced 9 commands to guild 123456789012345678
INFO relay: Logged in as Relay#1234 (bot id here)
```

Discord should show Relay online, with the status **Listening to the queue · /play**.

Leave the terminal open. Closing it, or pressing Ctrl+C, stops the bot.

## 7. Test every command

Join a **voice channel** in your server first. Relay plays into the channel you are in.

1. `/play autumn` — Relay joins and starts the closest free recording.
2. `/nowplaying` — title, artist, length, a progress bar, and your name as the requester.
3. `/pause` — sound stops, the song stays loaded.
4. `/resume` — sound continues from the same moment.
5. `/volume 30` — quieter. Then `/volume 80`.
6. `/play light between` — a second song is **queued**, not played over the first.
7. `/queue` — now playing, then the waiting list.
8. `/loop song` — the current song will repeat when it ends. `/loop` with nothing after it cycles the mode. `/loop off` turns it off.
9. `/skip` — the next song starts. If the queue is empty, playback stops.
10. `/stop` — queue cleared, Relay leaves the voice channel.
11. Optional: `/play` plus a direct `https://…` link to an MP3, OGG, WAV, FLAC, or M4A you are allowed to use.

Try a command while you are **not** in a voice channel. Relay should explain that you need to join one, instead of crashing.

## Project layout

```text
bot/main.py              Starts Discord, sets the listening status, syncs commands
bot/config.py            Reads DISCORD_TOKEN and DISCORD_GUILD_ID
bot/cogs/music.py        The slash commands
bot/player/sources.py    Finds Archive.org audio and checks direct links
bot/player/engine.py     Queue, pause, skip, loop, volume, autoplay
bot/player/parse.py      Duration and text helpers
bot/ui/embeds.py         The message cards
tests/test_parse.py      Tests that do not need Discord
requirements.txt
.env.example
```

Run the helper tests (no token needed):

```bash
python -m unittest discover -s tests
```

## When something goes wrong

**The slash commands do not appear.**  
You invited the bot before `applications.commands` was checked, or a global sync has not finished. Re-invite with both scopes. For instant updates, set `DISCORD_GUILD_ID` and restart. Global commands can take up to an hour.

**Commands appear twice.**  
That happens if they were synced both to one server and globally. Pick one style. For a class bot, `DISCORD_GUILD_ID` is the simple choice. Kick the bot and invite it again if the duplicates stick.

**Relay joins and stays silent.**  
FFmpeg is not installed, or a new terminal was not opened after adding it to PATH. The bot also needs **Speak** in that channel. Stage channels are fussier; use a normal voice channel while testing.

**"Join a voice channel first."**  
You ran the command from text chat while your Discord voice was disconnected.

**"No playable recording found."**  
Try a shorter or different title. The search only looks at free netlabel and open-audio collections, not every song ever recorded.

**"That site does not allow bots…"**  
You pasted YouTube, Spotify, or a similar catalog link. Search by name instead, or paste a direct file link.

**The bot exits immediately talking about DISCORD_TOKEN.**  
`.env` is missing, in the wrong folder, or the token is still `paste-your-token-here`.

**"Improper token" in the log.**  
The token was reset, copied with an extra space, or is not a bot token. Reset it and update `.env`. Do not wrap it in quotes.

## How a song gets played

1. `/play` sends the words to Internet Archive's public search, limited to netlabels and open audio.
2. Relay picks an MP3 from the best matching item and remembers who asked.
3. It joins your voice channel.
4. FFmpeg reads that file and Discord sends the audio.
5. When FFmpeg finishes, the queue advances on its own.

Only play audio you are allowed to play. The starter search is aimed at music artists published for free sharing. A direct link is your responsibility.
