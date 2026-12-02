from flask import Flask, send_from_directory, request, make_response
from flask_socketio import SocketIO, join_room, emit
from threading import Thread
import time
from pathlib import Path
from centigrade.engine.types import *
from .projections import public_view,player_view,host_view
from .identity import IdentityStore

ROOM_PLAYERS='players'; ROOM_SCREEN='screen'; ROOM_HOST='host'

def create_app(game,host_key='change-me'):
    app=Flask(__name__,static_folder=None); app.config['SECRET_KEY']='centigrade'
    sio=SocketIO(app,async_mode='threading',cors_allowed_origins='*')
    ids=IdentityStore(); sid_pid={}; host_sids=set()

    def broadcast():
        sio.emit('public',public_view(game),room=ROOM_SCREEN)
        sio.emit('host_state',host_view(game),room=ROOM_HOST)
        for sid,pid in list(sid_pid.items()): sio.emit('player_state',player_view(game,pid),room=sid)

    def command(func,*args):
        try: func(*args)
        except (RuleError,ValueError) as e: emit('error',{'message':str(e)},room=request.sid)
        broadcast()

    @app.route('/')
    def player(): return send_from_directory(app.static_folder or 'centigrade/web/static','player.html')
    @app.route('/screen')
    def screen(): return send_from_directory(app.static_folder or 'centigrade/web/static','screen.html')
    @app.route('/host')
    def host():
        if request.args.get('key')!=host_key: return 'Forbidden',403
        return send_from_directory(app.static_folder or 'centigrade/web/static','host.html')
    @app.route('/static/<path:path>')
    def static_file(path): return send_from_directory(app.static_folder or 'centigrade/web/static',path)

    @sio.on('connect')
    def connect():
        join_room(request.sid)
        token=request.cookies.get('cg_token')
        if token:
            pid=ids.rejoin(request.sid,token)
            if pid: sid_pid[request.sid]=pid

    @sio.on('join')
    def join(data):
        name=(data or {}).get('name','').strip()
        existing=next((pid for pid,p in game.state.players.items() if p.name.lower()==name.lower()),None)
        token=(data or {}).get('token') or request.cookies.get('cg_token')
        pid=ids.rejoin(request.sid,token)
        if pid:
            emit('joined',{'pid':pid},room=request.sid)
            emit('player_state',player_view(game,pid),room=request.sid); return
        if existing:
            emit('error',{'message':'Name already taken'},room=request.sid); return
        try: pid=game.add_player('host1',name)
        except RuleError as e: emit('error',{'message':str(e)},room=request.sid); return
        ids.tokens['token-'+pid]=pid; ids.sid_to_pid[request.sid]=pid; sid_pid[request.sid]=pid
        emit('joined',{'pid':pid,'token':'token-'+pid},room=request.sid); broadcast()

    @sio.on('choose')
    def choose(data): command(game.choose,sid_pid.get(request.sid),data['role'],data['team'])
    @sio.on('offer')
    def offer(data): command(game.offer_influence,sid_pid.get(request.sid),data['recipient'],int(data['amount']))
    @sio.on('accept_offer')
    def accept(data): command(game.accept_offer,sid_pid.get(request.sid),int(data['offer_id']))
    @sio.on('decline_offer')
    def decline(data): command(game.decline_offer,sid_pid.get(request.sid),int(data['offer_id']))
    @sio.on('start_attempt')
    def start(data): command(game.start_attempt,sid_pid.get(request.sid),data['partner'],Goal(data['goal']))
    @sio.on('accept_attempt')
    def accept_attempt(data): command(game.accept_attempt,sid_pid.get(request.sid),int(data['attempt_id']))
    @sio.on('decline_attempt')
    def decline_attempt(data): command(game.decline_attempt,sid_pid.get(request.sid),int(data['attempt_id']))
    @sio.on('commit_funding')
    def commit_funding(data): command(game.commit_funding,sid_pid.get(request.sid),int(data['attempt_id']),int(data['amount']))
    @sio.on('select_category')
    def select_category(data): command(game.select_category,sid_pid.get(request.sid),int(data['attempt_id']))
    @sio.on('begin_attempt')
    def begin_attempt(data): command(game.begin_attempt,sid_pid.get(request.sid),int(data['attempt_id']))
    @sio.on('attempt_submit')
    def submit(data): command(game.submit_attempt,int(data['attempt_id']),sid_pid.get(request.sid),data.get('payload',{}))
    @sio.on('vote')
    def vote(data): command(game.cast_vote,sid_pid.get(request.sid),data['candidate'])
    @sio.on('nominate')
    def nominate(data): command(game.nominate,sid_pid.get(request.sid),data['endorsee'])
    @sio.on('committee_vote')
    def committee_vote(data): command(game.cast_committee_vote,sid_pid.get(request.sid),data['team'])
    @sio.on('choose_card')
    def choose_card(data): command(game.choose_card,sid_pid.get(request.sid),data['choice_id'],data['code'])
    @sio.on('play_card')
    def play_card(data): command(game.play_card,sid_pid.get(request.sid),data['card_id'],data.get('args',{}))
    @sio.on('respond_blackmail')
    def respond_blackmail(data): command(game.respond_blackmail,sid_pid.get(request.sid),int(data['play_id']),data.get('discard_card'))
    @sio.on('respond_coalition')
    def respond_coalition(data): command(game.respond_coalition,sid_pid.get(request.sid),int(data['request_id']),bool(data['accept']))
    @sio.on('respond_extraordinary')
    def respond_extraordinary(data): command(game.respond_extraordinary,sid_pid.get(request.sid),int(data['request_id']),bool(data['accept']))
    @sio.on('cast_influence')
    def cast(data): command(game.cast_influence,sid_pid.get(request.sid),data['candidate'],int(data['amount']))
    @sio.on('final_vote')
    def final(data): command(game.cast_final_vote,sid_pid.get(request.sid),data['team'])

    @sio.on('join_screen')
    def join_screen(): join_room(ROOM_SCREEN); emit('public',public_view(game),room=request.sid)
    @sio.on('join_host')
    def join_host(data):
        if (data or {}).get('key')!=host_key: emit('error',{'message':'Forbidden'},room=request.sid); return
        join_room(ROOM_HOST); host_sids.add(request.sid); emit('host_state',host_view(game),room=request.sid)

    host_commands={
        'lock_roster':lambda d:game.lock_roster('host1'),'begin':lambda d:game.begin_game('host1'),
        'close_selection':lambda d:game.close_selection('host1'),'open_seat_vote':lambda d:game.open_seat_vote('host1'),
        'begin_seat_vote':lambda d:game.begin_seat_vote('host1'),
        'close_seat_vote':lambda d:game.close_seat_vote('host1'),'end_open_floor':lambda d:game.end_open_floor('host1'),
        'open_final_vote':lambda d:game.open_final_vote('host1'),
        'close_final_vote':lambda d:game.close_final_vote('host1')
    }
    host_commands['begin_next_phase']=lambda d:game.begin_next_phase('host1')
    host_commands['open_investigation']=lambda d:game.open_investigation('host1')
    @sio.on('host')
    def host_event(data):
        if request.sid not in host_sids: emit('error',{'message':'Forbidden'},room=request.sid); return
        action=(data or {}).get('action'); fn=host_commands.get(action)
        try:
            if action=='reassign_player': game.set_team('host1',data['pid'],data['team'])
            elif action=='set_role': game.set_role('host1',data['pid'],data['role'])
            elif fn: fn(data)
            else: raise RuleError('Unknown host action')
        except (RuleError,ValueError) as e: emit('error',{'message':str(e)},room=request.sid)
        broadcast()

    def ticker():
        while True:
            time.sleep(1); game.tick()
            broadcast()
    Thread(target=ticker,daemon=True).start()

    app.static_folder=str(Path(__file__).parent / 'static')
    return app,sio
