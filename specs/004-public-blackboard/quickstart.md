# Quickstart: Validating the Public Blackboard

Details are in the [contracts](contracts/) and [data model](data-model.md).

## Prerequisites

- uv, with the Playwright browsers installed (see `README.md`)
- JDK 25 or later and Maven 3.9 or later
- For real sign-in only: a Google OAuth client (below)

If antivirus HTTPS inspection stops Maven downloading, set this first. It uses the Windows certificate store,
with checking still on:

```powershell
$env:MAVEN_OPTS = "-Djavax.net.ssl.trustStoreType=Windows-ROOT"
```

If uv reports `UnknownIssuer`, add `--system-certs` to the uv command.

## Build and test

```powershell
mvn -f blackboard-pen/pom.xml package
```

Expect `BUILD SUCCESS` and files in `src/website/static/blackboard-pen/`.

```powershell
uv run pytest
```

```powershell
uv run pytest -m firefox --browser firefox
```

The other checks in `README.md` (lock file, Ruff, ty) must pass too.

## Set up Google sign-in (the site owner)

1. In Google Cloud Console, create a project and set up the consent screen with the `openid` and `email`
   scopes only.
2. Create an OAuth client of type "Web application" with these redirect addresses:
   - `http://127.0.0.1:8000/blackboard/sign-in/callback`
   - `http://localhost:8000/blackboard/sign-in/callback`
   - `https://<your domain>/blackboard/sign-in/callback`
3. Put the client ID and secret, a random session secret of at least 32 characters, and the approved
   addresses in the [settings](data-model.md#settings-additions-website_-prefix). Never commit them.

## Scenarios

Run `uv run website` and open <http://127.0.0.1:8000/blackboard>.

| # | Do this | Expect |
|---|---|---|
| 1 | Open the page signed out | Board visible, toolbar disabled apart from signing in, no cookies |
| 2 | Sign in with an approved account | Tools enabled, account button green; one cookie, path `/blackboard` |
| 3 | Sign in with another account | "isn't approved" message, tools disabled, no cookie |
| 4 | Draw while a signed-out window is open | White line appears in both within 3 seconds |
| 5 | Compare the toolbar in both windows, and while messages are shown | It never changes size |
| 6 | Draw in red with a mouse, then on a phone | Line follows the pointer; the page does not scroll; both windows match |
| 7 | Draw past the edge and release outside the window | Stroke ends at the edge; the next one is separate |
| 8 | Choose Erase and click someone else's line | It is highlighted, then goes from both windows |
| 9 | Choose "Erase everything", cancel, then confirm | Nothing happens, then both windows are empty |
| 10 | Choose a colour and tool while another window draws | Both choices are kept |
| 11 | Go offline, then draw | Reported as not saved; it is sent with the next line once online |
| 12 | Use only the keyboard | Everything except drawing works |
| 13 | Turn JavaScript off | Viewing and sign-in work; the note is shown |
| 14 | Take an editor off the list and restart | Their next change is refused |
| 15 | `uv run website-board clear` | Asks first, then empties the board |

## Container

```powershell
docker compose -f build/compose.yml up -d --build
```

- Change a `.java` file without running Maven: the build **fails** and names the difference.
- Delete `src/website/static/blackboard-pen/`: the build fails.
- Add items, then recreate the container: the items are still there (SC-005).
