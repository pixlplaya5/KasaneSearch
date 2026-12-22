# KasaneSearch

A customizable, self-hosted metasearch website with a Y2K-inspired interface. The frontend is Python/Flask and server-rendered HTML; SearXNG does the search aggregation; SQLite caches responses briefly.

**Search categories:** Web, Images, Videos, and Audio/Music.  
**Query syntax:** `"exact phrase" (additional search terms)`  
**SafeSearch:** Off, Moderate, and Strict (forwarded to SearXNG).  
**Frontend:** no JavaScript required; deliberately simple HTML 4.01-style markup and CSS.

> KasaneSearch is a metasearch frontend, not a full-web crawler. It asks the configured SearXNG instance to retrieve results from the engines enabled there. Search coverage and SafeSearch support depend on those engines.

> [!WARNING]
> KasaneSearch is completely vibe-coded and may include inaccuracies.

## Project layout

```text
KasaneSearch/
|-- app.py                  Flask routes and page rendering
|-- config.py               User-facing JSON settings
|-- database.py             SQLite response cache
|-- query_parser.py         Quoted phrase / default prefix parser
|-- search_client.py        SearXNG API client and result normalizer
|-- requirements.txt
|-- settings.json           Created automatically on first run
|-- docker-compose.yml      Local SearXNG service
|-- .env.example            Example Docker/application environment
|-- searxng/settings.yml    SearXNG JSON API and image-proxy settings
|-- templates/              Server-rendered HTML templates
|-- static/classic.css      Early-2000s-inspired styling
|-- static/logo.png         Site logo
|-- static/favicon.ico      Site favicon
|-- tests/                  Unit tests
|-- run_windows.bat
|-- run_unix.sh
```

## Requirements

- Python 3.10 or newer.
- Docker Desktop (Windows/macOS) or Docker Engine + Compose plugin (Linux) for the bundled SearXNG service.
- An internet connection for the configured external search engines.

The Python app and SearXNG are FOSS, so no paid API keys are required. External search engines may have their own availability, rate limits, or terms of use.

## Quick start: Windows

1. Install Python 3.10+ and Docker Desktop. Make sure Docker Desktop is running.
2. Open PowerShell in this project directory.
3. Copy the example environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

4. Edit `.env` and replace `SEARXNG_SECRET` with a long random value.
5. Start the local search backend:

   ```powershell
   docker compose up -d
   ```

6. Run `run_windows.bat`, or use PowerShell manually:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python app.py
   ```

7. Open **http://127.0.0.1:80/** in your browser.

## Quick start: Linux

1. Install Python 3.10+, Docker Engine, and the Docker Compose plugin.

   1a. Python
   ```sh
   sudo apt update
   sudo apt upgrade
   sudo apt install python3-full 
   ```
   1b. Docker
   ```sh
   curl -sSL https://get.docker.com | sh
   sudo usermod -aG docker $USER
   sudo reboot
   ```
   
2. Copy `.env.example` to `.env`, and edit `SEARXNG_SECRET` and `KASANESEARCH_SECRET_KEY` to different long random values.
3. Start SearXNG:

   ```sh
   docker compose up -d
   ```

4. Start KasaneSearch:

   ```sh
   ./run_unix.sh
   ```

5. Open **http://127.0.0.1:80/**.

To stop SearXNG, run `docker compose down`. The named `searxng-cache` volume is retained. Use `docker compose down -v` only if you also intend to delete that cache volume.

## Search categories and query syntax

The search pages are:

- `/web?q=...`
- `/images?q=...&date_range=day` (optional date filter: `day`, `month`, or `year`)
- `/videos?q=...`
- `/audio?q=...`

The search form uses a normal GET request, so it works without JavaScript. The categories map to SearXNG's `general`, `images`, `videos`, and `music` categories. Image Search also has an Image date selector: Any time, Past 24 hours, Past month, and Past year. KasaneSearch passes the selected range to SearXNG as `time_range` and includes it in the SQLite cache key, so filtered and unfiltered results are kept separate. This is provider-dependent: SearXNG forwards date ranges only to engines that support them, and not every image engine exposes reliable publication dates.

Examples:

```text
"Google" (image search)
"cantaloupe" fruit
memes
```

When a query starts with a quoted phrase, KasaneSearch preserves the phrase as an exact phrase and removes one optional pair of parentheses around the remaining terms. When no leading phrase is present, an optional default prefix from `settings.json` is prepended as a quoted phrase.

## Configuration

The app creates `settings.json` at first launch. The `/settings` page lets a local user change site name, tagline, default quoted prefix, default SafeSearch level, result count, and whether to show the source engine. For safety, this page only accepts changes from loopback connections. You can also edit `settings.json` while the app is stopped.

Example:

```json
{
    "site_name": "KasaneSearch",
    "tagline": "The web at your fingertips!",
    "default_safesearch": "moderate",
    "default_prefix": "kasane teto",
    "results_per_page": 20,
    "cache_ttl_seconds": 300,
    "show_result_engine": true
}
```

Environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `SEARXNG_URL` | `http://127.0.0.1:8080` | SearXNG base URL |
| `KASANESEARCH_HOST` | `127.0.0.1` | Flask listen address |
| `KASANESEARCH_PORT` | `80` | Flask listen port |
| `KASANESEARCH_REQUEST_TIMEOUT` | `18` | Provider request timeout, seconds |
| `KASANESEARCH_DATABASE` | `data/kasanesearch.sqlite3` | SQLite cache path |
| `KASANESEARCH_SETTINGS` | `settings.json` | Settings file path |
| `KASANESEARCH_DEBUG` | `0` | Flask debug mode; keep disabled outside development |
| `KASANESEARCH_SECRET_KEY` | random per process | Flask session signing key; set a persistent random value for deployments |

The Compose file binds SearXNG to `127.0.0.1:8080` only. Do not expose that port publicly. Flask communicates with it locally.

## SearXNG configuration

The bundled `searxng/settings.yml` enables JSON output (required by the Python client) and a default Moderate SafeSearch level. Image proxying is disabled so result thumbnails can load directly from their original image hosts through the custom frontend. The app sends SearXNG's `safesearch` request parameter on each query. SearXNG can only filter with engines that implement SafeSearch, so Off/Moderate/Strict are best-effort provider settings rather than an absolute content guarantee.

The configuration explicitly enables the general-web `bing` engine alongside `duckduckgo`. SearXNG's stock configuration has the Bing web engine disabled by default, while separate Bing image/video engines can still be available. This improves the chance that ordinary web searches return results when DuckDuckGo is temporarily challenged or rate-limited. It does not guarantee availability: upstream providers can still block or throttle an IP address.

If the backend starts but searches fail, inspect it with:

```sh
docker compose logs -f searxng
```

You can check the JSON API locally after SearXNG starts:

```sh
curl "http://127.0.0.1:8080/search?q=test&categories=general&safesearch=1&format=json"
```

In the JSON response, check `results` and `unresponsive_engines`. An empty `results` array with `unresponsive_engines` entries usually means the upstream search engines were blocked, rate-limited, timed out, or served a CAPTCHA. KasaneSearch now displays these engine errors on the results page. You can also open `http://127.0.0.1:8080/preferences` and check which engines are active for the General category. After changing `searxng/settings.yml`, restart the container:

```sh
docker compose down
docker compose up -d
```

KasaneSearch's cache-key version was bumped in this release, so previously cached empty web responses will not mask the newly enabled provider.

The SearXNG JSON format must remain enabled in `searxng/settings.yml` under `search.formats`.

## Run as a service

For a simple Windows deployment, install the requirements in a virtual environment and use Waitress:

```powershell
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:80 app:app
```

On Linux:

```sh
. .venv/bin/activate
waitress-serve --listen=127.0.0.1:80 app:app
```

For LAN access, bind Flask to the LAN interface or `0.0.0.0`, then firewall the port appropriately. The preference-editing page will remain restricted to loopback; edit `settings.json` locally instead. For public internet hosting, put the app behind a maintained HTTPS reverse proxy and authentication/access controls. Do not expose the development server or an unauthenticated settings page to the public internet.

## Vintage browser compatibility notes

The pages avoid JavaScript, flexbox, grid, client-side rendering, and HTML5-only controls. They use a classic document type, basic forms, tables, links, and CSS. Image thumbnails are loaded directly from external image hosts rather than through the private SearXNG port. This improves compatibility but cannot guarantee that every vintage browser can use a modern HTTPS endpoint: old TLS stacks, certificate stores, SNI support, and image-host TLS requirements may prevent connections. For testing very old browsers, use a trusted LAN-only HTTP connection; do not expose unencrypted HTTP search traffic or an unprotected server to the public internet.

## Tests

Run the included unit tests (including Flask search-route regression tests):

```sh
python -m unittest discover -s tests -v
```

## Known limitations / next steps

- Search engines can change, rate-limit, or block automated requests. This is controlled by the configured SearXNG engines, not by KasaneSearch.
- The Audio category uses SearXNG's `music` category; results may include audio pages, radio services, and music-related sources rather than direct downloadable audio files.
- SafeSearch support varies by provider. Strict mode is not a guarantee that every unsafe result is blocked. Image date filtering is also provider-dependent; engines without time-range support may return unfiltered image results.
- Video and audio results are displayed as ordinary links; the site does not embed modern players, which helps old-browser compatibility.
- The current cache is time-based and intentionally small. It is not a persistent web index.
- Add authentication before allowing non-local users to administer settings, and review search provider terms before operating a public instance.

## References

- [SearXNG Search API](https://docs.searxng.org/dev/search_api.html)
- [SearXNG Docker installation](https://docs.searxng.org/admin/installation-docker.html)
- [SearXNG settings](https://docs.searxng.org/admin/settings/settings.html)
- [Flask installation and requirements](https://flask.palletsprojects.com/en/stable/installation/)
- [Welcome to the Internet (Kasane Teto ver.) - apet](https://www.youtube.com/watch?v=LiNYOmT-Kcw)
