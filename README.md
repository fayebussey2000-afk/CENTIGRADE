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

## Simulator

```sh
python -m centigrade.sim --players 30 --red-fraction 0.4 --runs 500 --influence-per-aristocrat 5
```

## Tests

```sh
python -m pytest -v
```
