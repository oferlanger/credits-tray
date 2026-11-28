# Security

Credits Tray handles API keys, so please report problems privately. Use GitHub's
**Report a vulnerability** button on this repository's **Security** tab, not a public issue.

## What the app does with your data

- **Keys and tokens** are stored in Windows Credential Manager as generic credentials named
  `CreditsTray/<service>/<field>`. They are read only to call that one service. The app never writes them to a
  file or a log, and never sends them anywhere else.
- **Readings** (numbers, plan names, renewal dates) are stored in `%APPDATA%\CreditsTray\readings.json`.
- **The local receiver** listens only on `127.0.0.1:47811`. It accepts readings only with a custom header, which
  web pages cannot send without a permission check that it never grants.
- **The Chrome extension** asks for each site separately, only when you click **Allow**. It calls only the
  balance address listed for each service and posts the answer only to `127.0.0.1`.
- **The web lookup** runs Claude Code with only the WebSearch and WebFetch tools. It sends only the service name
  you typed.

## Good practice

Use a read-only, billing-only or limited key when the service offers one. Run `uninstall.ps1 -RemoveData` to remove
every saved key.
