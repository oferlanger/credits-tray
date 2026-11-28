# Credits Tray

**Your paid AI and API services' balances, always on the Windows taskbar.**

![Credits Tray: the panel open above the taskbar, the readout next to the clock](docs/images/hero.png)

You pay for ElevenLabs, OpenRouter, HeyGen, Twilio and a few more, and each one shows its balance on a different
page. Credits Tray puts them all next to your clock. One bar per service: gold means fine, amber means getting
low, red means almost out. Click the bar for the full picture.

- **Works with your tools, not a fixed list.** Type a service's name. Credits Tray finds out how to read it, from a
  built-in list or with a web lookup.
- **Keys stay on your PC.** Each key goes into Windows Credential Manager. It is never written to a file, a log, or
  this repository.
- **Nothing to run by hand.** It starts with Windows and reads every service in the background.

All numbers in these pictures are made up. Run `python -m credits_tray demo` to see the app with the same
sample numbers.

---

## Install in 3 steps

You need **Windows 10 or 11** and **Python 3.10 or newer**.
[Get Python](https://www.python.org/downloads/), and when its installer opens, tick **Add python.exe to PATH**.

1. **Download.** Click the green **Code** button at the top of this page, then **Download ZIP**, and unzip it
   somewhere permanent, for example `Documents\Credits Tray`.
2. **Install.** Double-click **`install.cmd`** in that folder. When Windows asks, allow it.
3. **Add your tools.** The **Your tools** window opens by itself. Type your services and click **Find them**.

That's it. The readout appears next to the clock and stays there, even after a restart.

> **Web lookup:** a service that is not in the built-in list is looked up with
> [Claude Code](https://claude.com/claude-code), so install it and sign in once. Services in the built-in list work
> without it.

## Adding a tool

![The Your tools window: current tools, the box to type new ones, and a card with the key field](docs/images/setup.png)

1. Type the names, one per line: `ElevenLabs`, `OpenRouter`, anything you pay for.
2. Each tool gets a card. It says how the tool is read, what to paste, and where to find it in that service's
   settings.
3. Paste the key, click **Test** to see the real balance, then click **Add**.

You can open this window again later. Right-click the readout or the tray icon, then choose **Add or edit tools**.

## What you see

| | |
|---|---|
| ![The taskbar readout](docs/images/chip-2x.png) | **The readout.** Bars for up to six services. The top line shows one balance; the bottom line shows the service that needs attention most. Drag it sideways to move it. |
| ![The panel](docs/images/panel.png) | **The panel.** Click the readout to open it. Each service shows what is left, how much was used, the plan and the renewal date. A service with no limit gets a bar against the most you ever had. |

## How each service is read

```mermaid
flowchart LR
    A[You type a name] --> B{In the built-in list?}
    B -- yes --> D[Card with what to paste]
    B -- no --> C[Web lookup with Claude Code] --> D
    D --> E[Paste key once, Test, Add]
    E --> F[(Windows Credential Manager)]
    E --> G[Read every 15 minutes]
    G --> H[Readout and panel]
```

| How | Used when | You give it |
|---|---|---|
| **API** | The service has an official balance or usage endpoint | An API key or token, pasted once |
| **Chrome** | The balance shows only inside the signed-in web app | Nothing: your own Chrome reads it (see below) |
| **Desktop app** | The service's desktop app keeps the numbers on your PC | Nothing |
| **Claude connector** (experimental) | Your Claude account has a connector with a balance tool | Nothing |
| **Link** | There is no way to read it automatically | Nothing: the row opens the usage page |

**Built in:** ElevenLabs, Twilio, OpenRouter (API), HeyGen (Chrome), Wispr Flow (desktop app). As links: OpenAI,
Anthropic API, Claude, Midjourney, Runway, Suno, Replicate, Higgsfield. Anything else goes through the web lookup.

### Services read in Chrome

Some balances, such as HeyGen's plan credits, appear only inside the signed-in web app. A small Chrome extension
reads them with your own session. Set it up once:

1. Open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked**, and pick the
   `chrome-extension` folder.
2. Click the Credits Tray extension icon, then **Allow** next to each site.

The extension works only on the sites you allow and calls only each service's balance address. It hands the answer
only to the app on your own PC (`127.0.0.1`).

## Moving to another PC or another Claude account

Your tool list and keys are never in the program folder, so copying the folder is safe. To move your setup:

```powershell
python -m credits_tray export my-tools.json    # your tool list, no keys
python -m credits_tray import my-tools.json    # on the new PC, after install.cmd
```

Then paste each key again in **Add or edit tools**. Keys already in a `.env` file? Run
`python -m credits_tray import-env path\to\.env`. It copies only the variables your tools name and never prints a
value. A different Claude account needs nothing more.

## Questions

**Does it cost anything?** No. It is free and open source. It reads your balances; it never buys, tops up or
changes anything.

**Is my key safe?** It goes into Windows Credential Manager, protected by your Windows sign-in, under
`CreditsTray/<tool>/<field>`. The app never writes it to disk, never logs it, and never shows it again. Use a
read-only or billing-only key when the service offers one.

**The readout is missing.** Right-click the tray icon and choose **Quit**. Then double-click `run.pyw` in the
program folder to start it again. Drag the readout sideways to move it.

**A service shows "n/a" or "Add key".** Open **Add or edit tools**, click **Change key**, paste it again and
**Test**. The panel row also shows the last error in plain words.

**Can I see it before adding my own tools?** Yes: `python -m credits_tray demo`.

**How do I remove it?** Double-click `uninstall.cmd`. To also delete your tool list and saved keys, run
`powershell -File uninstall.ps1 -RemoveData`.

## Command line

```text
python -m credits_tray demo          see it with sample numbers
python -m credits_tray list          your tools and their last reading
python -m credits_tray add NAME      find a tool, ask for its key, test, add
python -m credits_tray test ID       read one tool now
python -m credits_tray remove ID     remove a tool and its saved key
```

## Privacy

- Keys: Windows Credential Manager only. Never in a file, a log or this repository.
- Your tool list, readings and settings: `%APPDATA%\CreditsTray`. Nothing personal is kept in the program folder.
- Reading a balance contacts only that service. The web lookup sends Claude only the service name you typed.
- The tests scan every file in this repository for keys, tokens and personal paths before each change.

## Contributing

New services are the most useful contribution. See [CONTRIBUTING.md](CONTRIBUTING.md). Found a security problem?
See [SECURITY.md](SECURITY.md).

## License

MIT. The Assistant font in `fonts/` is under the SIL Open Font License (`fonts/OFL.txt`).
