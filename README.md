# Wave Radio for SoundTouch

Play live internet radio on a compatible Bose SoundTouch speaker. Your computer relays the stream over Wi-Fi. Your phone acts as a remote, so you can lock it or switch apps without interrupting playback.

## Start on Windows

1. Install Python 3.11 or later with Python on PATH. Select **Code → Download ZIP** on GitHub and extract the folder. Double-click **Start Wave Radio.cmd**. The launcher creates a virtual environment and installs the listed dependencies from PyPI on first use.
2. Run Wave Radio on a computer connected to the same trusted home network as your speaker. Leave the console running and keep the computer awake.
3. In the browser, choose **Connect SoundTouch**. If discovery misses your speaker, enter its IPv4 address from your router’s connected devices.
4. Pick **New Year’s party**, **Christmas**, **Featured**, **World**, **Decades**, or **All radio**. Tap a station to start and the square button to stop. The volume slider changes the actual speaker volume.
5. For phone control, click **Phone remote** on the computer. Scan the QR code with your phone camera on the same Wi-Fi. Pair again after restarting Wave Radio.

## Choosing stations

- **All radio** browses the Radio Browser directory by popularity, name, genre, language or country. Select **Load more stations** to continue.
- **New Year’s party** searches for dance, disco, party and other live stations. Results change as the directory changes. These are live broadcasts. There is no scheduled countdown or on-demand song selection.
- **Favorites** are local to each browser. **Add station** accepts a public direct MP3 or AAC stream. Prefer MP3. HLS, playlists, premium accounts and protected streams are unsupported. Broadcasters may include ads.

## Networking and privacy

The controller opens at http://127.0.0.1:18767 on your PC. Speakers need local HTTP control on TCP 8090 and DLNA AVTransport on TCP 8091. Some firmware and models may be incompatible. PC audio is available for Bluetooth or AUX.

If the app waits for the speaker, check that the speaker can reach the PC. Allow inbound TCP 18767 for Wave Radio only from your speaker and paired phone on your trusted network. Keep your firewall enabled. Avoid guest network isolation. Never forward this port on your router. If device addresses change, update your rules.

The server listens on all IPv4 interfaces. Phone access uses a random bearer token and local HTTP without encryption. Anyone with the link and network access can control playback. Keep the QR code private. **Disconnect all phones** or restart the server to revoke access. Use only trusted networks and stream URLs. Do not enter private or signed URLs. Station searches and audio requests go to third-party directories and broadcasters. No developer API keys are required.

## Run from source

With Python 3.11 on Windows, open a terminal in this folder and run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe radio.py
```

To build the standalone Windows executable, run

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe -m PyInstaller WaveRadio.spec
```

The executable appears under `dist`. Run `python -m unittest` in the environment to check directory filtering and URL handling without a speaker.

Independent community project. No affiliation with Bose, Radio Browser or the broadcasters. No audio files are distributed.

## Usage and third-party services

This repository provides original source for personal listening on a trusted local network. You may download, run and modify the application for personal use. No music, playlists, logos, third-party packages or rights to broadcasts are included. Use only streams you are authorized to access and respect each broadcaster’s terms and territorial restrictions. Do not use this app to publicly rebroadcast music.

Station metadata comes from [Radio Browser](https://api.radio-browser.info/), which makes its directory data public domain. The audio remains subject to its own rights. The directory receives search requests and broadcasters receive stream requests from your computer. The app opens the Party category when loaded. No analytics are added.

[SoundTouch developer information](https://www.bose.com/soundtouch-end-of-life-row) is available from Bose. Product names identify compatibility. Review the upstream licenses before redistributing any build containing [Python](https://docs.python.org/3/license.html), [Segno](https://pypi.org/project/segno/), [zeroconf](https://pypi.org/project/zeroconf/), [certifi](https://pypi.org/project/certifi/), [PyInstaller](https://pyinstaller.org/en/stable/license.html) or their dependencies.
