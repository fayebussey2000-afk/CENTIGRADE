Centigrade Implementation Plan
> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
Goal: Build the Centigrade party game: a pure-Python rules engine, a simulator that drives it, and a Flask web app with player, host and cosmetic views.
Architecture: An event-sourced engine with no web dependency. A `Game` validates commands, appends events, and derives `GameState` by replaying the log, so host edits and reversals are just more events. The simulator drives `Game` directly. A thin Flask-SocketIO layer turns socket messages into commands and serves three role-specific projections of the state.
Tech Stack: Python 3.10+, Flask, Flask-SocketIO (threading mode), pytest, vanilla HTML/JS with a vendored socket.io client (the venue wifi may have no internet).
Spec: `docs/superpowers/specs/2026-11-10-centigrade-design.md`
Global Constraints
15-40 players; one laptop, single process, venue wifi; no accounts, no installs.
Backend is Python/Flask. The engine and simulator must not import Flask or SocketIO.
Roles (Engineer, Politician, Aristocrat) are public. Teams (Red, Blue) are secret: visible only to that player, the server and hosts. No view served to other players or the monitor may contain a team.
No caps on role or team counts.
Three electors (bomb, committee, final vote); a team needs at least two to win. Default committee is 3 seats, independent of player count.
Final-vote weight is 1 plus the influence the player holds. Players may vote either team.
Rule values are `Config` fields, never constants: committee seats, influence supply, bomb start factor, step, threshold, attempt timeout, attempt cooldown/limit, name-the-pair flag, tie winner.
The final result is never sent to phones or the monitor. Only the host view can read it.
Decisions the plan makes (not in the spec)
Phases: `LOBBY -> LOCKED -> SELECTION -> OPEN_FLOOR -> FINAL_VOTE -> FINISHED`.
Player ids are `"p1"`, `"p2"`, ... in join order. Hosts are plain strings (e.g. `"host1"`).
Randomness (minigame choice, committee tie-break) is drawn when a command runs and stored in the event data, so replay is deterministic.
Replay is tolerant: an event that becomes invalid after an earlier event is voided is skipped and its id is listed in `state.skipped` (shown in the host audit log).
Readiness is a signed float. The bomb is "ready" when `readiness > bomb_threshold` (default 0). Start = `-bomb_start_factor * (red_count - blue_count)`, so the majority team starts behind. Defaults: factor 0.5, step 1.0, timeout 300 s, `influence_per_aristocrat` 5.
One `tie_winner` setting (default Blue) resolves every tie except committee seat votes, which use a stored random draw.
Cast influence goes to the Politician's non-transferable `backing`; transferred influence goes to `influence`. Final weight = 1 + influence + backing.
An Engineer may be in only one open bomb attempt at a time.
Host pages require a `HOST_KEY` printed at server start (`/host?key=...`). `/screen` is public and serves public data only.
File Structure
```
pyproject.toml, .gitignore
centigrade/engine/{config,types,events,game,influence,bomb,committee,finale,audit}.py
centigrade/minigames/{base,echo_code,coin_match}.py
centigrade/sim/{params,runner,__main__}.py
centigrade/web/{app,projections,identity,__main__}.py
centigrade/web/static/{player.html,screen.html,host.html,app.css,vendor/socket.io.min.js}
tests/{helpers.py, test_*.py}
```
Each engine module owns one domain: it defines its event handlers (`HANDLERS: dict[str, Callable[[GameState, Event], None]]`) and its `Game` command functions. `game.py` composes them.
Review Focus
Everyone picks the same role/team: zero Politicians, fewer than two Engineers, or one-sided teams must not crash and must give defined electors. (Task 4, Task 5)
Ties: committee seat vote, final vote, readiness exactly at threshold. (Task 3, 4, 5)
Second device claiming a taken name; a refreshed phone rejoining; a player who vanishes mid-attempt or mid-vote. (Task 3, 8)
Host reverses a transfer after the influence was passed on or cast. (Task 6)
Pending offers when the final vote opens, and any action attempted while influence is frozen. (Task 5)
---
Task 1: Scaffold, config, event log, lobby and selection
Files:
Create: `pyproject.toml`, `.gitignore` (include `.superpowers/`), `centigrade/engine/{__init__,config,types,events,game}.py`, `tests/helpers.py`, `tests/test_lobby.py`
Interfaces:
Produces:
`types.py`: `Role`, `Team`, `Phase` enums (str values); `Player(id, name, role, team, influence, backing, claimed)`; `GameState(config, phase, players, offers, attempts, readiness, seats, seat_votes, final_votes, final_weights, skipped, result)`; `InvalidEvent`, `RuleError` (raised for rejected commands).
`config.py`: `Config` dataclass with the fields in "Decisions" above, all defaulted.
`events.py`: `Event(id:int, type:str, actor:str, data:dict, ts:float, voided:bool)`; `reduce(config, events) -> GameState` (applies non-voided events via the registered handlers, catching `InvalidEvent`).
`game.py`: `Game(config=None, rng=None, clock=time.time)` with `events`, `state` (derived, cached per append), `_append(type, actor, data) -> int`, `void(host, event_id)`, and commands `add_player(host, name) -> str`, `lock_roster(host)`, `begin_game(host)`, `choose(player_id, role, team)`, `close_selection(host)`.
`tests/helpers.py`: `HOST = "host1"`; `make_started_game(picks: list[tuple[Role, Team]], config=None) -> Game` returning a game in `OPEN_FLOOR` with players `p1..pn` holding those picks.
[ ] Step 1: Write failing tests in `tests/test_lobby.py`
```python
def test_roster_locks_before_begin():
    g = Game(); g.add_player(HOST, "Ann"); g.lock_roster(HOST)
    with pytest.raises(RuleError): g.add_player(HOST, "Bob")
def test_picks_editable_until_selection_closed():
    g = Game(); pid = g.add_player(HOST, "Ann"); g.lock_roster(HOST); g.begin_game(HOST)
    g.choose(pid, Role.ENGINEER, Team.RED); g.choose(pid, Role.POLITICIAN, Team.BLUE)
    assert g.state.players[pid].role == Role.POLITICIAN
    g.close_selection(HOST)
    with pytest.raises(RuleError): g.choose(pid, Role.ENGINEER, Team.RED)
def test_no_caps_on_roles_or_teams():
    g = make_started_game([(Role.ARISTOCRAT, Team.RED)] * 20)
    assert g.state.phase == Phase.OPEN_FLOOR
def test_start_readiness_penalises_majority():
    g = make_started_game([(Role.ENGINEER, Team.RED)] * 6 + [(Role.ENGINEER, Team.BLUE)] * 4)
    assert g.state.readiness == -0.5 * 2   # red majority starts away from "ready"
def test_replay_is_deterministic_and_void_skips_event():
    g = make_started_game([(Role.ENGINEER, Team.RED)] * 2)
    assert reduce(g.config, g.events).players == g.state.players
```
[ ] Step 2: Run `pytest tests/test_lobby.py -v`. Expected: FAIL (import errors).
[ ] Step 3: Implement the modules above. `choose` is allowed only in `SELECTION`; `close_selection` computes the starting readiness from the final allocation. Unclaimed picks (a player who never chose) default to no role and are excluded from counts.
[ ] Step 4: Run `pytest -v`. Expected: PASS.
[ ] Step 5: Commit: `git init` first (the folder is not a repo), then `git add -A && git commit -m "feat: engine scaffold, event log, lobby and selection"`.
---
Task 2: Influence ledger
Files:
Create: `centigrade/engine/influence.py`, `tests/test_influence.py`
Modify: `centigrade/engine/game.py` (register handlers and commands), `types.py` (`Offer`)
Interfaces:
Consumes: `Game._append`, `Player.influence`.
Produces: `Offer(id, sender, recipient, amount, status)` with status `PENDING|ACCEPTED|DECLINED|CANCELLED`; `Game.offer_influence(sender_id, recipient_id, amount: int) -> int`, `accept_offer(player_id, offer_id)`, `decline_offer(player_id, offer_id)`. Aristocrats receive `config.influence_per_aristocrat` when selection closes (add to the `close_selection` handler).
[ ] Step 1: Write failing tests
```python
def test_supply_goes_to_aristocrats_only():
    g = make_started_game([(Role.ARISTOCRAT, Team.RED), (Role.ENGINEER, Team.BLUE)])
    assert g.state.players["p1"].influence == 5 and g.state.players["p2"].influence == 0
def test_offer_escrows_then_accept_credits():
    g = make_started_game([(Role.ARISTOCRAT, Team.RED), (Role.ENGINEER, Team.BLUE)])
    oid = g.offer_influence("p1", "p2", 3)
    assert g.state.players["p1"].influence == 2
    g.accept_offer("p2", oid); assert g.state.players["p2"].influence == 3
def test_decline_refunds_sender():
    ...  # p1 back to 5, p2 stays 0
def test_recipient_can_pass_on():
    ...  # p2 offers received influence to p3
def test_cannot_overspend_or_accept_someone_elses_offer(): ...  # RuleError both
```
[ ] Step 2: Run `pytest tests/test_influence.py -v`. Expected: FAIL.
[ ] Step 3: Implement `offer_influence` (balance drops on offer), `accept_offer`/`decline_offer` (only the recipient, only while PENDING; decline refunds).
[ ] Step 4: Run `pytest -v`. Expected: PASS.
[ ] Step 5: Commit: `git commit -am "feat: influence ledger with escrow"`.
---
Task 3: Bomb attempts and minigame interface
Files:
Create: `centigrade/engine/bomb.py`, `centigrade/minigames/{__init__,base,echo_code,coin_match}.py`, `tests/test_bomb.py`, `tests/test_minigames.py`
Modify: `game.py`, `types.py` (`Attempt`, `Goal`)
Interfaces:
Produces:
`Goal` enum `READY|NOT_READY`; `Attempt(id, a, b, goal, minigame, status, outcome, started_at)` with status `PENDING|ACTIVE|DONE|CANCELLED`, outcome `SUCCESS|FAILURE|None`.
`Game.start_attempt(initiator, partner, goal) -> int`, `accept_attempt(partner, attempt_id)`, `finish_attempt(attempt_id, success: bool)`, `tick(now=None)` (times out attempts older than `attempt_timeout_s`; a timeout is a FAILURE).
`minigames.base.Minigame` protocol: `name: str`; `new_round(rng) -> dict` (hidden round data); `views(round) -> dict[str, dict]` (keys `"a"`, `"b"`); `submit(round, slot: str, payload: dict) -> bool | None` (True/False when the round resolves, else None). `minigames.REGISTRY: dict[str, Minigame]`. Placeholders: `echo_code` (A sees a code, B must type it) and `coin_match` (both must submit the same side).
[ ] Step 1: Write failing tests
```python
def _pair(goal):  # two Red engineers
    g = make_started_game([(Role.ENGINEER, Team.RED)] * 2)
    aid = g.start_attempt("p1", "p2", goal); g.accept_attempt("p2", aid); return g, aid
def test_success_moves_toward_agreed_goal():
    g, aid = _pair(Goal.READY); before = g.state.readiness
    g.finish_attempt(aid, True); assert g.state.readiness == before + g.config.bomb_step
def test_failure_moves_the_opposite_way():
    g, aid = _pair(Goal.READY); before = g.state.readiness
    g.finish_attempt(aid, False); assert g.state.readiness == before - g.config.bomb_step
def test_abandoned_attempt_fails_after_timeout():
    clock = FakeClock(); g = make_started_game([...], clock=clock) ...
    clock.advance(301); g.tick()
    assert g.state.attempts[aid].outcome == Outcome.FAILURE
def test_only_engineers_and_one_open_attempt_each(): ...  # RuleError
def test_readiness_exactly_at_threshold_is_not_ready(): ...
def test_cooldown_and_limit_config_enforced(): ...  # config.attempt_cooldown_s, attempt_limit
def test_every_registered_minigame_resolves(): # per game: drive views/submit to True and to False
```
(`make_started_game` accepts an optional `clock`; extend the helper.)
[ ] Step 2: Run `pytest tests/test_bomb.py tests/test_minigames.py -v`. Expected: FAIL.
[ ] Step 3: Implement the bomb handlers and commands. `start_attempt` picks a random registered minigame via the game rng and stores its name and round data in the event. `finish_attempt` stores outcome and applies the readiness delta in its handler.
[ ] Step 4: Run `pytest -v`. Expected: PASS.
[ ] Step 5: Commit: `git commit -am "feat: bomb attempts, timeout failure, minigame plug-in"`.
---
Task 4: Committee votes
Files:
Create: `centigrade/engine/committee.py`, `tests/test_committee.py`
Modify: `game.py`, `types.py` (`SeatVote`)
Interfaces:
Consumes: `Player.influence`, `Player.backing`.
Produces: `SeatVote(seat:int, open:bool, ballots:dict[voter,candidate], backing:list[tuple[voter,candidate,amount]], winner)`; `Game.open_seat_vote(host)` (next seat; candidates are Politicians without a seat), `cast_vote(voter, candidate)` (replaces any earlier ballot), `cast_influence(voter, candidate, amount)` (amount leaves `influence`, adds to the candidate's `backing`, and counts as that many extra votes), `close_seat_vote(host) -> str` (winner id; ties broken by a stored rng draw). `state.seats: list[str]`.
[ ] Step 1: Write failing tests
```python
def test_politician_wins_at_most_one_seat():
    g = _committee_game(politicians=4); w1 = _run_vote(g, winner_hint="p1"); w2 = _run_vote(g, winner_hint="p1")
    assert w2 != w1
def test_cast_influence_adds_votes_and_backing():
    g.cast_influence("p1", "p3", 3)
    assert g.state.players["p1"].influence == 2 and g.state.players["p3"].backing == 3
    assert tally(g.state.seat_votes[0])["p3"] == 3 + ...   # plus ballots
def test_influence_can_be_split_and_cast_in_any_of_the_votes(): ...
def test_tie_resolved_by_stored_draw_and_replays_identically(): ...
def test_open_vote_with_no_eligible_politicians_raises(): ...  # RuleError, no crash
def test_non_candidates_and_closed_votes_rejected(): ...
```
[ ] Step 2: Run `pytest tests/test_committee.py -v`. Expected: FAIL.
[ ] Step 3: Implement. `tally(seat_vote) -> dict[candidate, int]` is a public helper (reused by the host election view).
[ ] Step 4: Run `pytest -v`. Expected: PASS.
[ ] Step 5: Commit: `git commit -am "feat: committee votes with secret influence"`.
---
Task 5: Close the floor, final vote and scoring
Files:
Create: `centigrade/engine/finale.py`, `tests/test_finale.py`
Modify: `game.py`, `types.py` (`Result`)
Interfaces:
Produces: `Game.end_open_floor(host)` (cancels pending offers and refunds escrow; times out open attempts as failures; snapshots `final_weights[player] = 1 + influence + backing`; phase `FINAL_VOTE`), `cast_final_vote(voter, team)`, `close_final_vote(host) -> Result`, `Game.result() -> Result | None`. `Result(bomb: Team, committee: Team, final: Team, winner: Team, red_weight: int, blue_weight: int)`. Bomb elector is Red if `readiness > threshold` else Blue. Committee elector is the team holding most seats (seat holders' secret teams; no seats or a tie gives `config.tie_winner`). Any tie resolves to `config.tie_winner`.
[ ] Step 1: Write failing tests
```python
def test_weight_is_one_plus_influence_and_backing(): ...
def test_two_of_three_wins(): ...  # bomb Red, committee Red, final Blue -> Red
def test_weights_snapshotted_and_influence_frozen():
    g.end_open_floor(HOST)
    with pytest.raises(RuleError): g.offer_influence("p1", "p2", 1)
def test_pending_offers_refunded_when_floor_closes(): ...
def test_final_vote_tie_goes_to_tie_winner(): ...
def test_degenerate_games_have_defined_results():  # no politicians, one engineer, all one team
def test_result_unavailable_before_close(): ...
```
[ ] Step 2: Run `pytest tests/test_finale.py -v`. Expected: FAIL.
[ ] Step 3: Implement the scoring as a pure function `score(state) -> Result` in `finale.py` so the simulator and the host view call the same code.
[ ] Step 4: Run `pytest -v`. Expected: PASS.
[ ] Step 5: Commit: `git commit -am "feat: final vote and electors"`.
---
Task 6: Host edits, reversals and audit queries
Files:
Create: `centigrade/engine/audit.py`, `tests/test_audit.py`
Modify: `game.py`
Interfaces:
Produces: `Game.set_role(host, pid, role)`, `set_team(host, pid, team)` (events carrying the host id); `void_event(host, event_id)`; `void_attempt(host, attempt_id)` (voids the resolution event and appends `attempt_cancelled`, so the readiness reverts and the attempt cannot time out again); `audit.player_log(state_or_game, pid) -> list[dict]`, `audit.bomb_log(game) -> list[dict]` (pair, goal, minigame, outcome, readiness before/after), `audit.election_view(game, seat) -> dict` (each ballot with voter, candidate, and each influence cast with amount, plus tally), `audit.host_log(game)` (all events incl. voided and `state.skipped`).
[ ] Step 1: Write failing tests
```python
def test_set_team_changes_state_and_is_logged_with_host(): ...
def test_void_transfer_removes_its_effect(): ...
def test_void_after_pass_on_skips_dependent_event_and_flags_it():
    # p1 -> p2 (3), p2 -> p3 (3); void the first; the second is skipped, listed in state.skipped
def test_void_after_cast_is_flagged_not_crashing(): ...
def test_void_attempt_reverts_readiness_and_blocks_timeout(): ...
def test_player_log_lists_sent_received_declined_reversed(): ...
def test_election_view_shows_who_voted_for_whom(): ...
```
[ ] Step 2: Run `pytest tests/test_audit.py -v`. Expected: FAIL.
[ ] Step 3: Implement. `void_event` marks `Event.voided` and refreshes state through `reduce`.
[ ] Step 4: Run `pytest -v`. Expected: PASS.
[ ] Step 5: Commit: `git commit -am "feat: host edits, reversals and audit queries"`.
---
Task 7: Simulator
Files:
Create: `centigrade/sim/{__init__,params,runner,__main__}.py`, `tests/test_sim.py`
Interfaces:
Consumes: `Game`, `finale.score`.
Produces: `SimParams(players=30, red_fraction=0.5, engineer_fraction, politician_fraction, aristocrat_fraction, trustworthiness=0.8, giving_willingness=0.7, attempts_per_engineer=2, seats=3, seed=0, config_overrides: dict)`; `run_game(params) -> SimOutcome(result, readiness, ...)`; `run_many(params, n) -> Summary` (win rate per team and per elector); CLI `python -m centigrade.sim --players 30 --red-fraction 0.4 --runs 500 --influence-per-aristocrat 5`. Agents: a Red engineer in a pair throws the puzzle with probability `1 - trustworthiness` when the partner is Blue (and vice versa); Aristocrats give each unit with probability `giving_willingness`, favoring teammates; non-secret behavior is otherwise random but seeded.
[ ] Step 1: Write failing tests
```python
def test_same_seed_same_outcome(): assert run_game(p) == run_game(p)
def test_all_red_players_always_red_wins():
    assert run_many(SimParams(red_fraction=1.0), 20).winner_rate[Team.RED] == 1.0
def test_summary_rates_sum_to_one(): ...
def test_cli_runs(capsys): main(["--players", "20", "--runs", "5"]); assert "Red" in capsys.readouterr().out
def test_engine_and_sim_do_not_import_flask():
    # run in a subprocess: import centigrade.engine, centigrade.sim; assert "flask" not in sys.modules
```
[ ] Step 2: Run `pytest tests/test_sim.py -v`. Expected: FAIL.
[ ] Step 3: Implement with a seeded `random.Random`, a fake clock, and only public `Game` commands.
[ ] Step 4: Run `pytest -v`. Expected: PASS.
[ ] Step 5: Commit: `git commit -am "feat: outcome simulator"`.
---
Task 8: Web server, identity and secret-safe projections
Files:
Create: `centigrade/web/{__init__,app,projections,identity,__main__}.py`, `centigrade/web/static/vendor/socket.io.min.js` (download a pinned 4.x release), `tests/test_web.py`, `tests/test_projections.py`
Modify: `pyproject.toml` (flask, flask-socketio, simple-websocket)
Interfaces:
Consumes: all `Game` commands, `audit.*`, `finale.score`.
Produces:
`projections.public_view(game) -> dict` (phase, readiness, seats as `{name, role}`, latest attempt as `{names (if config flag), status, outcome}`, last seat-vote event; no teams, balances, offers, ballots); `player_view(game, pid) -> dict` (own team, own influence/backing, own offers, roster with `{id, name, role}`, open ballot, own attempt); `host_view(game) -> dict` (everything plus result and logs).
`create_app(game: Game, host_key: str) -> (Flask, SocketIO)`. Routes: `/` (player), `/screen`, `/host?key=`. Socket events (one per command): `join {name}` (first claim wins; sets cookie `cg_token`; rejoin by cookie), `choose`, `offer`, `accept_offer`, `decline_offer`, `start_attempt`, `accept_attempt`, `attempt_submit {payload}`, `vote`, `cast_influence`, `final_vote`, plus host events mirroring host commands (with `reassign_player`, `finale`). After any command, broadcast fresh projections to each connection's room. A background task calls `game.tick()` every second.
`python -m centigrade.web --host 0.0.0.0` prints the player URL, QR-friendly room URL and the host URL with `HOST_KEY`.
[ ] Step 1: Write failing tests
```python
def _contains_team(obj): ...  # recursively look for "red"/"blue" values or "team" keys
def test_public_view_never_contains_teams_balances_or_offers():
    assert not _contains_team(public_view(game)) and "offers" not in public_view(game)
def test_player_view_shows_only_own_team():
    assert player_view(game, "p1")["me"]["team"] == "red"
    assert not any("team" in r for r in player_view(game, "p1")["roster"])
def test_offer_visible_only_to_sender_and_recipient(): ...
def test_second_device_cannot_claim_taken_name_but_cookie_rejoins(): ...
def test_host_events_require_host_key(): ...
def test_result_not_in_player_or_public_views_even_after_close(): ...
def test_socket_flow_two_players_start_attempt_and_vote(): # flask_socketio test client
```
[ ] Step 2: Run `pytest tests/test_web.py tests/test_projections.py -v`. Expected: FAIL.
[ ] Step 3: Implement the projections as pure functions first, then the socket layer with `async_mode="threading"`. Translate `RuleError` into an `error` socket message to the sender only.
[ ] Step 4: Run `pytest -v`. Expected: PASS.
[ ] Step 5: Commit: `git commit -am "feat: web server, identity and projections"`.
---
Task 9: Player page (one scroll)
Files:
Create: `centigrade/web/static/player.html`, `app.css`
Test: `tests/test_pages.py`
Interfaces:
Consumes: the `player_view` payload and socket events from Task 8.
Produces: a single scrolling page: join form; role/team picker while in selection; then, top to bottom, pending offers (Accept/Decline), the role action (Engineer: start an attempt by choosing a partner and goal; Politician: nothing to do; Aristocrat/any holder: send influence via name dropdown), an open committee ballot with an influence-cast control, the final ballot, an attempt panel rendering the placeholder minigames from `views`, and the roster with role badges. The player's own team shows in the header. No push notifications or sounds.
[ ] Step 1: Write failing tests
```python
def test_player_page_served_with_expected_sections():
    html = client.get("/").get_data(as_text=True)
    for el in ("id=\"offers\"", "id=\"role-action\"", "id=\"ballot\"", "id=\"roster\""): assert el in html
def test_socket_client_is_vendored_not_cdn():
    assert "http" not in re.findall(r'<script[^>]*src="([^"]+)"', html)[0]
```
[ ] Step 2: Run `pytest tests/test_pages.py -v`. Expected: FAIL.
[ ] Step 3: Implement the page in vanilla JS, mobile-first.
[ ] Step 4: Run `pytest -v`, then play through two browser tabs against `python -m centigrade.web` and confirm an offer appears at the top and a minigame is playable.
[ ] Step 5: Commit: `git commit -am "feat: player page"`.
---
Task 10: Cosmetic screen
Files:
Create: `centigrade/web/static/screen.html`
Test: `tests/test_pages.py`
Interfaces:
Consumes: `public_view`.
Produces: a full-screen animated bomb whose glow and tick rate follow readiness; the three committee seats below; a ticker showing only the latest bomb attempt (live line while playing, then the pair and result, replaced by the next); a finale animation that plays when the host sends `finale` and never shows the winner.
[ ] Step 1: Write failing tests
```python
def test_screen_page_served(): ...  # contains id="bomb", id="seats", id="ticker"
def test_screen_receives_only_public_view_payload(): # socket client on /screen gets no "team" anywhere
def test_ticker_payload_holds_a_single_attempt(): ...
```
[ ] Step 2: Run `pytest tests/test_pages.py -v`. Expected: FAIL.
[ ] Step 3: Implement with CSS animation driven by readiness.
[ ] Step 4: Run `pytest -v`; open `/screen` on a second display and confirm it updates as attempts run.
[ ] Step 5: Commit: `git commit -am "feat: cosmetic screen"`.
---
Task 11: Host console, end-to-end test and README
Files:
Create: `centigrade/web/static/host.html`, `README.md`, `tests/test_e2e.py`
Interfaces:
Consumes: `host_view` and host socket events.
Produces: a players table (name, role and team editable in place, influence, backing, seat), per-player audit log with Reverse buttons, bomb attempt log with reverse, an election view for each seat vote and the final vote showing who voted for whom, game controls in lifecycle order (add roster, lock, begin, close selection, open/close seat vote, end open floor, close final vote, finale), a config editor, and the result panel (visible only here). Multiple hosts allowed; each edit is logged with its host.
[ ] Step 1: Write failing test `test_full_night`: through the socket test client, six players join, pick roles, run one bomb attempt, one committee vote with an influence cast, end the floor, final vote, close; assert the host view shows a `result` and the player and screen payloads do not.
[ ] Step 2: Run `pytest tests/test_e2e.py -v`. Expected: FAIL.
[ ] Step 3: Implement the console page; README covers install, run, host key, sim CLI and a note that the monitor must be opened at `/screen`.
[ ] Step 4: Run `pytest -v` (all green), then a manual rehearsal with 3 phone browsers.
[ ] Step 5: Commit: `git add -A && git commit -m "feat: host console, e2e test, readme"`.