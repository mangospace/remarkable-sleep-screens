# reMarkable sleep screens

A new word on your reMarkable 2's sleep screen every day: its meaning, a piece of abstract art drawn for it, and a short meditation to go with it.

![Batch 1, screens 1–15](previews/batch_01_1.png)
![Batch 1, screens 16–30](previews/batch_01_2.png)

## Install (once)

You need a USB cable, the tablet connected to Wi‑Fi, and its SSH password. The password is in the tablet's
settings under **About → Copyrights and licenses** (on older software, **Settings → Help → About**), near the bottom.

1. Plug the tablet into your computer and wake it.
2. Run one command.

   **Mac or Linux** (Terminal):
   ```sh
   curl -fsSL https://raw.githubusercontent.com/mangospace/remarkable-sleep-screens/main/install.sh | ssh root@10.11.99.1 sh
   ```
   **Windows** (PowerShell):
   ```powershell
   curl.exe -fsSLo install.sh https://raw.githubusercontent.com/mangospace/remarkable-sleep-screens/main/install.sh
   scp install.sh root@10.11.99.1:
   ssh root@10.11.99.1 sh install.sh
   ```
3. Type the password when asked. The tablet's interface restarts once. Put the tablet to sleep to see today's word.

The installer checks the software version, downloads the screens, and sets up two small background services.

## How it works

- Screens live on the tablet in `/home/root/sleepscreens`, which software updates don't touch.
- Each new day, the first time you wake the tablet, it switches to that day's screen and restarts the
  interface, which takes a few seconds. reMarkable only reads the sleep image when its interface starts,
  so that once‑a‑day restart can't be avoided.
- When 7 or fewer days are left in a batch, the tablet quietly downloads the next one from this repository and
  checks every file against its checksum. If no new batch exists yet, it cycles through earlier screens.
- The day changes at midnight US Eastern time. To change that, edit `TZ_POSIX` in `/home/root/sleepscreens/config`.
- On software 3.2–3.13 and 3.20 or later, the screen is set with reMarkable's `SleepScreenPath` setting.
  On other versions it replaces the system sleep image directly.
- The tablet's built‑in `wget` can't use https, which GitHub requires, so the installer fetches the
  TLS‑capable `wget` built by the [Toltec](https://toltec-dev.org) project and checks its SHA‑256 before using it.
  The tablet only ever downloads images and text files after installation.

## After a reMarkable software update

Updates remove the background services. Run the install command again; your place in the sequence is kept.

## Handy commands (after `ssh root@10.11.99.1`)

```sh
sh /home/root/sleepscreens/sleepscreens.sh status         # today's screen, days left, recent log
sh /home/root/sleepscreens/sleepscreens.sh show 12        # put screen 12 up now
sh /home/root/sleepscreens/sleepscreens.sh refill --force # check GitHub for new batches now
sh /home/root/sleepscreens/sleepscreens.sh uninstall      # back to the reMarkable default
```

## Adding a batch

Screens are numbered (No. 001, 002, …) rather than dated, so batches can start any day.

1. Write `generator/data/batch_02.json` (same fields as `batch_01.json`) and add an art function for each word
   to `generator/art.py`. The next 90 words are listed in `generator/data/curated_words.csv`.
2. Render and preview:
   ```sh
   pip install -r generator/requirements.txt
   python generator/render.py generator/data/batch_02.json batches/batch_02
   python generator/contact.py batches/batch_02 previews/batch_02 15 5
   ```
3. Add a line `batch_02 31 60` to `index.txt`, commit, and push. Tablets pick it up when they get close to day 30.

## Repository layout

| Path | What it is |
|---|---|
| `install.sh` | The installer (built from `tablet/` by `python tablet/build.py`) |
| `tablet/` | The script and services that run on the tablet |
| `index.txt` | The list of batches the tablet checks |
| `batches/` | The screens, 1404×1872 grayscale PNGs, with checksums |
| `generator/` | Code, fonts and word data that draw the screens |
| `previews/` | Contact sheets for review |

## Credits

- Words selected from past New York Times Learning Network Words of the Day; definitions written for this project.
- Meditations are public‑domain translations, checked against Project Gutenberg texts: Marcus Aurelius
  (tr. George Long), Rumi (in F. Hadland Davis, 1907), Lao Tzu (tr. James Legge), Epictetus (tr. Hastings Crossley),
  Henry David Thoreau's *Walden*, and Ralph Waldo Emerson's *Essays*.
- Typeface: [EB Garamond](https://github.com/octaviopardo/EBGaramond12), SIL Open Font License (`generator/fonts/OFL.txt`).
