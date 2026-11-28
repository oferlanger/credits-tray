# Credits Tray

Your paid AI and API services' balances, always on the Windows taskbar.

A small readout sits next to the clock with one bar per service: gold means fine, amber means getting low,
red means almost out. Click it to open the full panel with each service's balance, what was used, the plan and
the renewal date.

You choose which services to watch. Type their names, for example "ElevenLabs" or "OpenRouter", and Credits Tray
finds out how to read each one. It checks a built-in list first, then looks the service up on the web through Claude Code.
You paste each key once. Keys stay in Windows Credential Manager on your PC and are never written to a file.

## What it can read

| How | When it is used | What you give it |
|---|---|---|
| **API** | The service has an official endpoint for balance or usage | An API key or token, pasted once |
| **Chrome** | The balance is visible only in the signed-in web app | Nothing: your own Chrome session reads it (extension included) |
| **Claude connector** (experimental) | Your Claude account has a connector for the service that has a balance tool | Nothing: uses Claude Code on this PC, once an hour |
| **Desktop app** | The service's desktop app keeps the numbers in a local file | Nothing |
| **Link** | There is no way to read it automatically | Nothing: the row opens the usage page |

Built in: ElevenLabs, Twilio, OpenRouter (API), HeyGen (Chrome), Wispr Flow (desktop app), and as links OpenAI, Anthropic API, Claude, Midjourney, Runway, Suno, Replicate, Higgsfield. Any other service goes through the web lookup.

## Install

You need Windows 10 or 11 and [Python 3.10 or newer](https://www.python.org/downloads/). When you install Python,
tick "Add to PATH". The web lookup also needs [Claude Code](https://claude.com/claude-code), installed and signed in.

Download this repository (the green **Code** button, then **Download ZIP**, or `git clone`), open the folder in
PowerShell and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

The installer adds two small Python packages (pystray and Pillow). It also puts Credits Tray in your Startup folder
and starts it. On the first start the **Your tools** window opens:

1. Type the paid tools you use, one per line, and click **Find them**.
2. Each tool gets a card. It says how the tool is read and where to find its key.
3. Paste the key, click **Test** to see the real balance, then click **Add**.

You can open the window again later from the tray icon or the readout's right-click menu, **Add or edit tools**.

### Services read in Chrome

Some services, such as HeyGen's plan credits, show their balance only in the signed-in web app. Credits Tray reads
those with a small Chrome extension, using your own session:

1. Open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked**, and pick the `chrome-extension`
   folder.
2. Click the Credits Tray extension icon and allow each site in the list.

The extension asks only for the sites you allow. It calls only the balance endpoint listed for each service.
It sends the reply only to the app on your own PC (`127.0.0.1`).

## Move to another PC or another Claude account

Your tool list and your keys never live in this folder. Move them like this:

```powershell
python -m credits_tray export my-tools.json   # the tool list, no keys
# on the new PC, after install.ps1:
python -m credits_tray import my-tools.json
```

Then paste each key again in **Add or edit tools**. If you already keep your keys in a `.env` file, you can run
`python -m credits_tray import-env path\to\.env` instead. It copies only the variables the tools name, and it never
prints a value. A new Claude account needs nothing more: the web lookup and the connectors use whichever
account Claude Code is signed in to.

## Command line

```text
python -m credits_tray list          tools and their last reading
python -m credits_tray add NAME      find, ask for the key, test, add
python -m credits_tray test ID       read one tool now
python -m credits_tray remove ID     remove a tool and its saved key
```

## Privacy

- Keys are stored in Windows Credential Manager under `CreditsTray/<tool>/<field>`. They are never written to
  disk by this app, never logged, and never shown again after you paste them.
- Your tool list, readings and settings are in `%APPDATA%\CreditsTray`. Nothing personal is kept in this folder.
- Reading a balance contacts only that service. The web lookup sends Claude only the service name you typed.
- `uninstall.ps1` removes the Startup entry. Run `uninstall.ps1 -RemoveData` to also delete the tool list and the
  saved keys.

## Add a service to the built-in list

Add a JSON file to `credits_tray/catalog/`. The format is the same one the web lookup returns; see `SPEC_SCHEMA` in
`credits_tray/spec.py`. Run `python -m unittest` before you send a pull request. The tests also check that no tracked
file contains a key, a token or a personal path.

## License

MIT. The Assistant font in `fonts/` is under the SIL Open Font License (`fonts/OFL.txt`).
