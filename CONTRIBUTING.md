# Contributing

Thanks for helping. The most useful contribution is a new service in the built-in list, so the next person
doesn't need the web lookup for it.

## Add a service

1. Find the service's official API page for balance, credits, quota or usage. If there is none, the service
   becomes a `link` entry. A `link` entry only opens the usage page.
2. Add `credits_tray/catalog/<service-id>.json`. Copy an existing entry:
   - `elevenlabs.json` for an API key in a header
   - `twilio.json` for basic auth with two fields
   - `openrouter.json` for a balance in dollars
   - `heygen.json` for a balance read in the signed-in web app (`browser`)
   - `wispr-flow.json` for a desktop app's local file
   - `openai.json` for a link

   Every key is described in `SPEC_SCHEMA` in `credits_tray/spec.py`.
3. Test it with your own key: `python -m credits_tray add "<name>"`.
4. Run `python -m unittest`. The tests check the catalog and scan every tracked file for keys and personal paths.
5. Open a pull request with the docs link in `docs_url`.

**Never commit a key, token, account ID, e-mail address or a path from your own PC.** The tests block the common
ones. You can block more words, such as your own name or company: list them, one per line, in
`local/forbidden.txt`. That folder is git-ignored, so the list itself is never committed.

## Change the app

- `credits_tray/readers.py` fetches a balance and turns it into a panel row.
- `credits_tray/ui.py` holds the panel and the taskbar readout.
- `credits_tray/setup.py` is the **Your tools** window.
- `credits_tray/discover.py` is the web lookup (`claude -p` with only WebSearch and WebFetch).
- `chrome-extension/` is the reader for `browser` services.

To see your change without your own data, run `python -m credits_tray demo`. To refresh the pictures, run
`python docs/take_screenshots.py` and then `python docs/make_images.py`.
