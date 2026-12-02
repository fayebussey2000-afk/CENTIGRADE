import argparse, secrets
from centigrade.engine.game import Game
from .app import create_app

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--host',default='0.0.0.0'); ap.add_argument('--port',type=int,default=5000); ap.add_argument('--host-key')
    a=ap.parse_args(); key=a.host_key or secrets.token_urlsafe(8)
    app,sio=create_app(Game(),key)
    print(f'Player: http://{a.host}:{a.port}/'); print(f'Screen: http://{a.host}:{a.port}/screen'); print(f'Host: http://{a.host}:{a.port}/host?key={key}')
    sio.run(app,host=a.host,port=a.port,allow_unsafe_werkzeug=True)

if __name__=='__main__': main()
