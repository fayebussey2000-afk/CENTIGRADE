# Centigrade

A local-party implementation of the Centigrade game.

## Install

```sh
python -m pip install -e .
```

## Run

```sh
python -m centigrade.web --host 0.0.0.0 --port 5000
```

The command prints the player, public screen, and keyed host URLs. Open the monitor at `/screen`.
The browser pages load the Socket.IO client from the Socket.IO CDN.

## Host from a MacBook on the same Wi-Fi

Run these commands in Terminal from the repository checkout. Find the MacBook's
Wi-Fi IP address under System Settings > Wi-Fi > Details, then replace the
example address below. Use that address on the MacBook too, rather than
`localhost`, so every browser has the same allowed origin.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[server]"
LAN_IP=192.168.1.23
export CENTIGRADE_HOST_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export CENTIGRADE_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export CENTIGRADE_ORIGIN="http://$LAN_IP:5000"
printf 'Host URL: http://%s:5000/host?key=%s\n' "$LAN_IP" "$CENTIGRADE_HOST_KEY"
gunicorn --workers 1 --threads 100 --bind 0.0.0.0:5000 centigrade.web.wsgi:app
```

Give players `http://192.168.1.23:5000/`, put
`http://192.168.1.23:5000/screen` on the display, and open
`http://192.168.1.23:5000/host?key=YOUR_HOST_KEY` privately on the host's
browser. Replace the example address with your MacBook's actual Wi-Fi IP and
`YOUR_HOST_KEY` with the value of `CENTIGRADE_HOST_KEY`. Keep Terminal open and
the MacBook awake. Allow incoming connections if macOS Firewall asks. All
devices must be on a Wi-Fi network that permits devices to reach each other.
While the roster is open, `/screen` shows a scannable QR code for the player URL;
it switches to the device display when the host locks the roster.
The browser's Socket.IO client currently loads from a CDN, so that network
also needs internet access.
Use this HTTP setup only on a trusted local network; use HTTPS when players
connect over the internet or an untrusted network.

## Internet-facing single-server deployment

On a Linux server, run one threaded Gunicorn worker from this repository. Keep
the repository checkout available: the public device images are served from
its `assets/` directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[server]"
export CENTIGRADE_HOST_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export CENTIGRADE_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export CENTIGRADE_ORIGIN='https://game.example.com'
gunicorn --workers 1 --threads 100 --bind 127.0.0.1:5000 centigrade.web.wsgi:app
```

Point an HTTPS reverse proxy at `127.0.0.1:5000` and replace
`game.example.com` with its public hostname. The player URL is `/`, the public
screen is `/screen`, and the host URL is `/host?key=` followed by the host key.
For example, with Caddy in a second terminal:

```sh
caddy reverse-proxy --from game.example.com --to 127.0.0.1:5000
```

Keep the host key and secret key stable for the lifetime of a game. Do not use
multiple Gunicorn workers or application replicas: game state and player
identities are held in this process's memory. A restart loses the game.

## Game flow

The host locks the roster and opens selection. Closing selection begins working
phase 1 and deals one private, role-compatible action card to each player with
a chosen role. The host opens each of three subcommittee elections in order.
At selection close, each extra Engineer on the larger team moves the device
five steps toward the smaller team; each extra Aristocrat moves it three steps.
The larger team draws Tier I or II cards, and the smaller team draws Tier II or
III cards. The chance of the outer tier rises with the team gap; at a 1:3
split or wider, every initial draw uses that tier. Equal teams each draw from
Tiers I and II with equal probability.
Eligible Politicians submit public platforms with up to three pledge points:
Briefing and Ballot Protection cost one point; Technical Commission and Voting
Authority cost two. The host locks platforms, then voters cast ballots and
players use election cards, then the host locks votes and cards and finishes the
election. Tied leaders go to a Politician-only runoff. The winner's promised
benefits are delivered automatically. A second private action card is dealt
after election 2.

After election 3, final preparation begins and an Extraordinary Election card
may still challenge a seat before the host opens the final mandate. Seated
Politicians cast their private committee votes during the final vote. The final
device, committee, and mandate results become public when the host closes it.

Engineers register an attempt with a partner, prepare cards and up to four
Influence in funding, lock in the funding to receive a random puzzle, and both
ready up to start the timer. Each
Engineer gets three ordinary attempts; the timer is normally 60 seconds.
Difficulty rises with completed attempts. A correct answer moves the device
three steps in the declared direction plus successful funding and card bonuses,
subject to the five-step bonus cap. Failure normally moves one step opposite.

Action cards are private, role-compatible, single-use, and cannot be traded.
The phone shows a card's play form only during its general window. The server
checks the specific timing, targets, one-card-per-player-per-contest limit, and
any required Influence before spending a card or transferring a gift. Coalition
Ticket and Extraordinary Election require the other candidate's consent;
Blackmail Dossier lets its target choose a discard or ballot penalty.

## Simulator

```sh
python -m centigrade.sim --players 30 --red-fraction 0.4 --runs 500 --influence-per-aristocrat 5
```

## Minigame test stub

Run a puzzle locally without starting the web app:

```sh
python -m centigrade.minigames --game schematic_matching --tier 2 --seed 7
```

The stub prints both private player views, then prompts for a slot and a JSON
submission. Use `{"code":"S1"}` for schematic matching, `{"moves":"RRDD"}`
for route finding, or `{"sequence":"Purge, Align, Seal, Charge, Test"}` for
procedure sequencing. These show payload shapes; whether an answer is correct
depends on the generated puzzle. The puzzle and expected answer stay generated
by the minigame; `--seed` makes a round repeatable.

## Tests

```sh
python -m pip install -e ".[test]"
python -m pytest -v
```
