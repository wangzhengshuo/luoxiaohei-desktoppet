"""Small local habits: window classes and preferred corners, never window text."""
import json
import math


class PetHabits:
    def __init__(self,path=None):
        self.path=path;self.windows={};self.home_key='';self.gifts=0;self.dirty=False
        if path:
            try:self.restore(json.loads(path.read_text(encoding='utf-8')))
            except (OSError,ValueError,TypeError):pass

    def restore(self,data):
        if not isinstance(data,dict):return
        rows=data.get('windows',{})
        if not isinstance(rows,dict):return
        for key,row in list(rows.items())[:32]:
            if not isinstance(key,str) or not key or len(key)>160 or not isinstance(row,dict):continue
            dwell=row.get('dwell',0);side=row.get('side',0);visits=row.get('visits',0)
            if not all(type(v) in (int,float) and math.isfinite(v) for v in (dwell,side,visits)):continue
            self.windows[key]={'dwell':max(0,min(1000000,dwell)),'side':max(0,min(1,side)),
                               'edge':'bottom' if row.get('edge')=='bottom' else 'top','visits':max(0,min(100000,int(visits)))}
        key=data.get('home','')
        if isinstance(key,str) and key in self.windows:self.home_key=key
        gifts=data.get('gifts',0)
        if type(gifts) is int:self.gifts=max(0,min(100000,gifts))

    def learn(self,spot,dt=0.,arrival=False,user_choice=False):
        key=spot.surface.key
        if not key:return
        if key not in self.windows:
            if len(self.windows)>=32:
                victim=min(self.windows,key=lambda k:self.windows[k]['dwell'])
                if victim==self.home_key:return
                del self.windows[victim]
            self.windows[key]={'dwell':0.,'visits':0,'edge':spot.edge,'side':spot.side}
        row=self.windows[key]
        row['dwell']+=max(0,min(.1,dt))
        if arrival or user_choice:
            row['visits']+=3 if user_choice else 1
            row['side']=spot.side;row['edge']=spot.edge
        if row['dwell']>=20 or user_choice:
            old=self.windows.get(self.home_key,{'dwell':0})
            if not self.home_key or row['dwell']>old['dwell']*1.2+10 or user_choice:self.home_key=key
        self.dirty=True

    def bias(self,spot):
        row=self.windows.get(spot.surface.key)
        if not row:return 0.
        corner=max(0.,1-abs(row['side']-spot.side)*3)
        return min(110.,row['visits']*5+row['dwell']/12)*corner+(25 if spot.surface.key==self.home_key else 0)

    def save(self):
        if not self.path or not self.dirty:return
        self.path.parent.mkdir(parents=True,exist_ok=True)
        temporary=self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps({'version':1,'windows':self.windows,'home':self.home_key,'gifts':self.gifts}),encoding='utf-8')
        temporary.replace(self.path);self.dirty=False
