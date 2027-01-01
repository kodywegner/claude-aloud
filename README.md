# claude-aloud

Reads Claude's replies out loud on Linux, using voices that run on your own computer. It works with the Chat and Code tabs of Claude Desktop, and with project pages.

This is an unofficial project. It isn't made by, or affiliated with, Anthropic.

## What You Need

- Linux with systemd, and Claude Desktop
- About 2 GB of free disk space while installing (1.3 GB afterwards)
- These packages. On Arch Linux:

```bash
sudo pacman -S --needed git python python-gobject at-spi2-core gtk4 libadwaita ffmpeg pipewire-audio
```

You don't need a graphics card. Only three optional voices use one: Aiden, Rupert and Savannah.

### Tested On

Arch Linux with KDE Plasma on Wayland and Claude Desktop 20.3155.1, on one computer. **Nothing else has been tested**: not other Linux systems, other desktops, X11, other versions of Claude Desktop, or non-Intel/AMD processors. It may work there, and the installer tells you what's missing.

## Install

```bash
git clone https://github.com/kodywegner/claude-aloud.git && ./claude-aloud/install.sh
```

The first half downloads this project into a folder called `claude-aloud`. The second half sets it up for your user, without `sudo`, and downloads the Emma voice.

Then quit Claude Desktop completely, open it again, and check the sound:

```bash
claude-aloud test
```

If the terminal says it can't find `claude-aloud`, use `~/.local/bin/claude-aloud` instead.

## Settings

Open **Claude Aloud** from the application menu, or run `claude-aloud settings`.

- **Voice** opens a list of all voices, with the engine each one uses. Pick one to use it, or to install it if you don't have it yet. **Remove** is in the same list.
- **Pronunciations** is for a word or a name that a voice says wrong. Add how it's written, and how to say it, spelled the way it sounds.
- **More Settings** has a switch for each part of the app, and the window's light or dark look.

In the Chat tab, reading starts with the first finished sentence, while Claude is still writing. In Code, only the last message is read, and it can't be told apart until Claude is done. **Read Progress Messages** reads everything Claude says between steps, and starts early there as well.

On a project's page with a thread open beside the chat, it reads only the chat. **When a Thread Is Open** changes that to the thread, or both.

### Shortcuts

**Stop Shortcut** can be a combination or any single key. A single key is taken from other programs only while a voice is reading, and works normally the rest of the time.

**Read From Here** is Meta+Alt+H. Highlight a few words in one of Claude's messages and press it. It reads from the start of that sentence to the end of the message, on Chat, Code and project pages, even when automatic reading is off. If the highlight covers several sentences, it starts with the first.

- With nothing highlighted, it reads the last message again.
- In your own messages, or in another program, it reads just the highlighted words. Programs that don't share their highlighted text need `wl-clipboard` installed.
- On other desktops, give a custom shortcut the command `claude-aloud read-from-here`.

### Voices

| Voice | Sounds Like | Runs On | Disk Space |
|---|---|---|---|
| Emma (default) | Woman, British English | Processor | 1.3 GB (0.7 GB download), shared by the first three |
| Heart | Woman, American English | Processor | Under 1 MB more |
| Michael | Man, American English | Processor | Under 1 MB more |
| Aiden | Man, American English | NVIDIA card with 6 GB or more | 6.7 GB (5.5 GB download) |
| Rupert | Man, British English | NVIDIA card with 6 GB or more | 6.9 GB (5.2 GB download), shared with Savannah |
| Savannah | Woman, American English | NVIDIA card with 6 GB or more | Under 1 MB more than Rupert |

A voice that is ready starts speaking in well under a second. After a break it has to load first, which took 3 to 5 seconds here, and 4 to 7 for Rupert and Savannah. The very first time after installing them, it took almost 20. It starts loading when you send a message, so it's often ready before the reply is. Above 1.4× speed, Aiden waits a few seconds at the start of long replies so he doesn't run out partway.

Aiden's engine and the one for Rupert and Savannah have 4.3 GB in common. That part is downloaded and stored once, so having both takes 9.3 GB.

While loaded, the first three use about 0.7 GB of memory, and up to 1.6 GB while speaking. Aiden uses about 2.2 GB of graphics memory, and Rupert or Savannah about 3.3 GB, plus about 2 GB of normal memory each. Those three unload after 10 minutes without speaking, or sooner if another program needs the graphics card. Aiden's engine and the other two's are never loaded at the same time. If the card is already busy, one of the first three voices speaks instead.

Rupert and Savannah can't be installed without an NVIDIA card. Their engine does run on a processor alone, but on a fast one with 20 threads it made speech slower than it plays (0.65 to 0.9 times), so there would be gaps. All three were tested on a card with 12 GB. The 6 GB minimum is worked out from the memory they use, not tried.

Rupert now and then starts a sentence in someone else's voice, about once in 150 sentences. The program checks for that before playing the sound, and makes that part again. It can still miss one, mostly in very short sentences.

Rupert and Savannah can also stop before the end of a text, mostly in lists with prices or model numbers. The program notices when a part is much too short, and goes on from there. Aiden sometimes sounds far too excited, so he starts each part in six ways at once and the calmest is played. About one part in 70 still came out excited here.

## Stop the Speech

- Press **Meta+Alt+X** (Meta is the Windows key). Change it or turn it off in the settings window.
- Send a new message, or run `claude-aloud stop`.

New replies never cut each other off. They wait their turn, and stopping clears the line.

The shortcut is set up only on KDE Plasma. On GNOME and other desktops, open the keyboard settings, add a custom shortcut, and give it this command, with your own user name in it:

    /home/YOUR-NAME/.local/bin/claude-aloud stop

## Commands

| Command | What It Does |
|---|---|
| `claude-aloud test` | Says a sentence |
| `claude-aloud settings` | Opens the settings window |
| `claude-aloud stop` | Stops speaking now |
| `claude-aloud read-from-here` | Reads from the highlighted words to the end of that message |
| `claude-aloud off` / `on` | Silences or resumes reading |
| `claude-aloud speed 1.3` | Changes the speed (0.5 to 2). Faster than that, words get lost |
| `claude-aloud install --voice heart` | Installs a voice and switches to it |
| `claude-aloud probe` | Shows what the Chat reader can see, without message text |
| `claude-aloud uninstall` | Removes everything |

## Update

From the folder where you ran the install command:

```bash
git -C claude-aloud pull && ./claude-aloud/install.sh
```

Your voice, speed and shortcut stay as they are.

## Uninstall

```bash
claude-aloud uninstall
```

This removes the program, its voices, your choices, the shortcut, and its lines in your Claude Code settings. The safety copies of `settings.json` stay where they are. You can then delete the `claude-aloud` folder you downloaded.

## How It Works

- **Code tab:** Claude Code has an official feature called hooks, which runs a program when a reply finishes.
- **Chat tab and project pages:** a small background service reads finished replies through the accessibility system, the way a screen reader does. **This part depends on how the app's page is laid out, so an update to Claude Desktop can break it.** If Chat goes silent after an update, that's the likely reason.

Code blocks are skipped, and symbols are said the way a person would: `1×` is "one x" and `3–6 s` is "3 to 6 seconds". Your own messages are never read, including copies of them that a project's thread shows. Opening an old chat stays silent, because only replies written while it runs are read.

### Privacy

Your replies are turned into sound on your computer and aren't sent anywhere. The voice engines run without internet access. The internet is used only to install voices, from pypi.org, pytorch.org, github.com and huggingface.co. A log in `~/.local/share/claude-aloud/spoken.log` lists when something was spoken and how long it was, but not the words.

### What It Changes on Your Computer

| Where | What |
|---|---|
| `~/.local/bin/claude-aloud` | The program |
| `~/.local/share/claude-aloud/` | Voices, fonts and the log |
| `~/.config/claude-aloud/` | Your choices |
| `~/.claude/settings.json` | Two hooks. Your old file is copied first |
| `~/.config/systemd/user/` | Two background services |
| `~/.local/share/applications/` | The menu entry and the stop shortcut |

It also turns on the desktop's accessibility setting while you're logged in, so apps share their text with screen readers.

## Arch Package

`packaging/arch/PKGBUILD` builds a package. After `makepkg -si`, run `/usr/bin/claude-aloud install` as yourself, and again after each update.

## Licence

Copyright (C) 2026 kodywegner

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version (`GPL-3.0-or-later`). It comes with no warranty. The full text is in [LICENSE](LICENSE).

In short: anyone can use and change it, but versions they share must stay open source under the same licence.

### What It Downloads

The settings window's fonts are included in `fonts/`, with their licences: Hack (MIT and Bitstream Vera) and Inter (SIL Open Font License 1.1).

The voices and libraries aren't included here. The installer downloads them from their official sources, under their own licences. Every package is listed in [engines/LICENCES.md](engines/LICENCES.md). The main ones:

| Part | Licence |
|---|---|
| Kokoro 82M and its voices (Emma, Heart, Michael) | Apache 2.0 |
| Qwen3-TTS (Aiden) | Apache 2.0 |
| ZONOS3-Mini and ZAC-1 (Rupert, Savannah) | Apache 2.0, notices in [engines/NOTICE-ZONOS3.txt](engines/NOTICE-ZONOS3.txt) |
| PyTorch | BSD |
| phonemizer-fork and espeak-ng, used by Kokoro for pronunciation | GPL 3 or later |
| num2words, soxr | LGPL 2.1 (soxr: or later) |
| certifi, tqdm, orjson | MPL 2.0, partly |
| regex | Apache 2.0, with older parts under CNRI's Python licence |
| NVIDIA CUDA libraries (Aiden, Rupert and Savannah only) | NVIDIA's own licence, not open source |

Nearly all the rest are MIT, BSD, ISC or Apache 2.0, which fit with the GPL. The last two rows in the table may not. That's fine for installing them yourself, but check their terms before sharing a bundle that contains them.

## Tests

```bash
python3 -m unittest discover tests
```
