"""Regenerates FigS_HIL.pdf (supplement Fig. S7) from reproduction/hil_pixhawk6c."""
import sys, json, glob, numpy as np, pandas as pd
import os
BASE=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','reproduction','hil_pixhawk6c')
sys.path.insert(0,os.path.join(BASE,'code'))
import hil_core as C
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
R=os.path.join(BASE,'runs')
r=C.load_route(os.path.join(BASE,'code','route_LR156.json'))
plt.rcParams.update({'font.size':7.5,'font.family':'serif','axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':0.6})
runs=[('N_01','N (pre-A2)','#9aa0a6','--'),('N_02','N','#2a6fbb','-'),('W_03','W','#d08a1b','-'),('B_02','B','#b8325a','-'),('Bcal_01','B$_{\\rm cal}$','#6b4fa0','-')]
fig,(a1,a2)=plt.subplots(1,2,figsize=(7.16,2.6),gridspec_kw=dict(width_ratios=[1.05,1]))
P0=C.items_xyz(r['items'])
a1.plot(P0[:,0]/1e3,P0[:,1]/1e3,color='#c9ccd1',lw=3.2,solid_capstyle='round',label='planned route',zorder=1)
for t in r['tasks']: a1.plot(t['x']/1e3,t['y']/1e3,'o',ms=2.6,mfc='white',mec='#333',mew=0.6,zorder=5)
h=r['home']; a1.plot(h['x']/1e3,h['y']/1e3,'s',ms=4,color='#222',zorder=6); a1.annotate('S6',(h['x']/1e3,h['y']/1e3),xytext=(6,-3),textcoords='offset points')
for run,lab,col,ls in runs[1:]:
    tel=pd.read_csv(f'{R}/{run}/telemetry.csv'); tt=tel[tel.rel_alt>1]
    a1.plot(tt.x/1e3,tt.y/1e3,color=col,lw=0.8,label=lab,zorder=3)
    ev=json.load(open(f'{R}/{run}/events.json'))['events']
    for e in ev:
        if e.get('kind')=='replan':
            row=tel.iloc[(tel.t-e['t']).abs().argmin()]; a1.plot(row.x/1e3,row.y/1e3,'v',ms=4,color=col,mec='white',mew=0.4,zorder=7)
a1.set_aspect('equal',adjustable='datalim'); a1.set_xlabel('East (km)'); a1.set_ylabel('North (km)')
a1.legend(frameon=False,fontsize=6.5,loc='upper left'); a1.set_title('(a) Executed tracks; $\\blacktriangledown$ in-flight replans',fontsize=7.5,loc='left')
Eu=r['uav']['usable_energy_J']/3.6e3
for run,lab,col,ls in runs:
    tel=pd.read_csv(f'{R}/{run}/telemetry.csv'); tel=tel[tel.E_used>0]
    a2.plot(tel.t/60,tel.E_used/3.6e3,color=col,lw=0.9,ls=ls,label=lab)
    ev=json.load(open(f'{R}/{run}/events.json'))['events']
    for e in ev:
        if e.get('kind')=='event':
            row=tel.iloc[(tel.t-e['t']).abs().argmin()]; a2.plot(row.t/60,row.E_used/3.6e3,'*',ms=7,color=col,mec='white',mew=0.4,zorder=6)
for f,lab,col in [(1.0,'$E_{\\rm usable}$','#333'),(0.85,'B$_{\\rm cal}$ limit','#6b4fa0'),(0.70,'B limit','#b8325a')]:
    a2.axhline(f*Eu,color=col,lw=0.6,ls=':'); a2.text(0.3,f*Eu+3,lab,fontsize=6,color=col)
a2.set_xlabel('Time since arming (min)'); a2.set_ylabel('Twin energy (Wh)'); a2.set_xlim(0,30)
a2.legend(frameon=False,fontsize=6.5,loc='lower right',ncol=1); a2.set_title('(b) Twin energy; $\\bigstar$ disturbance',fontsize=7.5,loc='left')
fig.tight_layout(); fig.savefig(os.path.join(BASE,'..','..','FigS_HIL.pdf'))
