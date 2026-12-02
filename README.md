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

## Game flow

The host locks the roster and opens selection. Closing selection begins working
phase 1 and deals one private, role-compatible action card to each player with
a chosen role. The host opens one subcommittee election at the end of each of
three working phases. Candidates name public endorsees during campaigning;
the host then opens the weighted ballot and closes it after voting. Tied leaders
go to a Politician-only runoff. The winner's endorsee privately chooses one of
two Tier I cards. A second private action card is dealt after election 2.

After election 3, there is one window for Extraordinary Election. The host then
opens investigation, prepares the final mandate, and opens final voting. Seated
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
