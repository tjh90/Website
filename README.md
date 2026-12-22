# Website

[![CI](https://github.com/tjh90/website/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/tjh90/website/actions/workflows/ci.yml)

Simple personal website, served by FastAPI with server-rendered Jinja2 templates. The theme
follows the visitor's light/dark preference, with a "Dark mode" switch in the navigation drawer;
in-place navigation is provided by a vendored copy of [htmx](https://htmx.org). The site's only cookie
keeps approved people signed in to the Blackboard; visitors who don't sign in get none.

## Pages

| Route | Page | Description |
|-------|------|-------------|
| `/` | Home | Landing page with external links (GitHub, PhD thesis, published paper) and a painting |
| `/anascramble` | Anascramble | Anagram solving aid: scrambles letters and tracks a partial solution |
| `/blackboard` | Blackboard | Shared board that anyone can view; approved people sign in with Google to draw, erase and import photos of handwriting |
| `/about` | About | Licence, source code link, and running revision, cookie statement and credits |

## Prerequisites

- [uv](https://docs.astral.sh/uv/)
- JDK 25 or later and [Maven](https://maven.apache.org/) 3.9 or later (to build the Blackboard's
  drawing module)
- Docker with Compose v2 (for deployment only)

## Build the drawing module

Freehand drawing on the Blackboard, and cropping photos to import, are written in Java
(`blackboard-pen/`) and compiled to JavaScript by [TeaVM](https://teavm.org). Build it before running the tests or deploying, and again after
changing anything in `blackboard-pen/`:

```bash
mvn -f blackboard-pen/pom.xml package
```

This replaces `src/website/static/blackboard-pen/`, which is git-ignored. The tests and the Docker
build fail if it is missing or doesn't match `blackboard-pen/`. Without it the site still runs, but
nobody can draw, and photos are imported whole.

Format the Java with:

```bash
mvn -f blackboard-pen/pom.xml spotless:apply
```

If antivirus HTTPS inspection on Windows causes a certificate ("PKIX path") error, tell Java to use
the Windows certificate store first:

```powershell
$env:MAVEN_OPTS = "-Djavax.net.ssl.trustStoreType=Windows-ROOT"
```

## Running locally

Install dependencies:

```bash
uv sync
```

Start the development server (with auto-reload) at <http://127.0.0.1:8000>:

```bash
uv run website
```

Set `WEBSITE_REVISION` to a git SHA to see the revision on the About page.

## Set up the Blackboard

Anyone can view the board. To let people edit it, set up Google sign-in:

1. In the [Google Cloud console](https://console.cloud.google.com/auth/overview), create a project,
   choose **Get started** and fill in the app's details, with the audience "External". No scopes need
   adding. While the app is in testing, add each editor as a test user under **Audience**.
2. Create an OAuth client ID of type "Web application" with these authorised redirect URIs:
   - `https://<your domain>/blackboard/sign-in/callback`
   - `http://127.0.0.1:8000/blackboard/sign-in/callback` (for local use)
   - `http://localhost:8000/blackboard/sign-in/callback` (for local use)
3. Set these environment variables, in `build/.env` for Docker or `.env` for local use. Both files are
   git-ignored; never commit them.

| Variable | Value |
|----------|-------|
| `WEBSITE_BLACKBOARD_EDITORS` | Approved Google account addresses, separated by commas |
| `WEBSITE_GOOGLE_CLIENT_ID` | From step 2 |
| `WEBSITE_GOOGLE_CLIENT_SECRET` | From step 2 |
| `WEBSITE_SESSION_SECRET` | At least 32 random characters; changing it signs everyone out |
| `WEBSITE_DATA_DIR` | Where to keep the board (default `data`; already set in Docker) |

Generate a session secret with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Start the site locally with the settings in `.env`:

```bash
uv run --env-file .env website
```

To add or withdraw an editor, change `WEBSITE_BLACKBOARD_EDITORS` and restart the site. Anyone withdrawn
can't change the board from then on, even if still signed in.

Anyone with edit access can remove single items on the page. To remove everything (it asks first):

```bash
uv run website-board clear
```

Or, when deployed with Docker:

```bash
docker compose -f build/compose.yml exec website website-board clear
```

## Quality checks

These run in CI on every push and pull request to `main`. [Build the drawing
module](#build-the-drawing-module) first.

```bash
uv lock --check
```

```bash
uv run ruff format --check
```

```bash
uv run ruff check
```

```bash
uv run ty check
```

```bash
uv run pytest
```

The browser tests need a Playwright browser. Install Chromium once:

```bash
uv run playwright install chromium
```

If Chromium can't be downloaded or launched on your machine (e.g. because of antivirus or TLS
interception), run the browser tests against an installed Microsoft Edge or Google Chrome
instead:

```bash
uv run pytest --browser-channel msedge
```

Some browser tests (themes, the Dark mode switch, in-place navigation, drawer animations and the
Blackboard) must also pass in Firefox, and CI runs them there. Install Firefox once and run them with:

```bash
uv run playwright install firefox
```

```bash
uv run pytest -m firefox --browser firefox
```

Check that the external links on the home page are reachable (run in CI on every PR as a non-blocking job):

```bash
uv run pytest -m external
```

## Vendored htmx

htmx is served from `src/website/static/js/htmx.min.js` (currently 4.0.1) rather than a CDN.
Dependabot cannot update it, so update it by hand:

1. Download the release tarball from the npm registry,
   `https://registry.npmjs.org/htmx.org/-/htmx.org-<version>.tgz`, into an empty temporary
   directory.
2. Check its integrity: the base64-encoded SHA-512 of the `.tgz` must match the `dist.integrity`
   value from `https://registry.npmjs.org/htmx.org/<version>`:

   ```bash
   echo "sha512-$(openssl dgst -sha512 -binary htmx.org-<version>.tgz | base64 -w0)"
   ```

3. Extract `package/dist/htmx.min.js` and replace `src/website/static/js/htmx.min.js` with it,
   unmodified.
4. Update `HTMX_VERSION` in `tests/integration/test_static.py`, read the release notes for
   breaking changes, and run all the quality checks (including the Firefox tests).

## Deploying with Docker

The site runs behind [Caddy](https://caddyserver.com/), which obtains and renews HTTPS
certificates from Let's Encrypt automatically.

1. Point your domain's DNS at the host and open ports 80 and 443.
2. Create the environment file and set `SITE_DOMAIN` and `LETSENCRYPT_EMAIL`:

   ```bash
   cp build/.env.example build/.env
   ```

   To let people edit the Blackboard, also fill in its settings ([Set up the
   Blackboard](#set-up-the-blackboard)).

3. [Build the drawing module](#build-the-drawing-module).
4. Build and start the site, recording the source revision for the About page:

   ```bash
   WEBSITE_REVISION=$(git rev-parse HEAD) docker compose -f build/compose.yml up -d --build
   ```

To try a deployment without using up Let's Encrypt rate limits, first set
`LETSENCRYPT_CA=https://acme-staging-v02.api.letsencrypt.org/directory` in `build/.env`. With the
default `SITE_DOMAIN=localhost`, Caddy uses its own local certificate authority instead.

Keep these volumes between deployments: `caddy_data` holds the certificates and `board_data` holds
everything on the Blackboard. To back up the board to `board-backup.sqlite3` while the site runs:

```bash
docker compose -f build/compose.yml exec website python -c "import sqlite3; sqlite3.connect('/data/board.sqlite3').backup(sqlite3.connect('/tmp/board-backup.sqlite3'))"
```

```bash
docker compose -f build/compose.yml cp website:/tmp/board-backup.sqlite3 .
```

## Licence

[GNU Affero General Public License v3.0](LICENSE). Third-party credits are listed on the site's
About page, and the licence files that must accompany third-party works are in
`src/website/static/licences/`.
