"""Juega una partida hasta el final en segundos (con el worker parado): python jugar.py <id> <semilla>, desde backend/."""
import sys, time
from datetime import timedelta
from sqlalchemy import select
from ptaspoly_api.db import utcnow, get_sessionmaker
from ptaspoly_api.models import Game
from ptaspoly_api.services import bots
from ptaspoly_api.services.games import run_timeouts
from ptaspoly_engine import SeededDice
d = SeededDice(int(sys.argv[2])); t = time.time()
with get_sessionmaker()() as db:
    for i in range(4000):
        run_timeouts(db, d, now=utcnow() + timedelta(seconds=90)); bots.bid_open_auctions(db, d, now=utcnow()+timedelta(minutes=5)); db.expire_all()
        g = db.scalar(select(Game).where(Game.public_id == sys.argv[1])); db.commit()
        if g.status == "finished" or time.time() - t > 100: break
    print(g.status, g.version, g.state["round"], round(time.time() - t))
