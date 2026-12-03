#!/usr/bin/env python3
"""抽出結果(features.geojson)をOSMの手描きポリゴン(osm_features.geojson)と突き合わせ、クラス別の適合率/再現率を出す。"""
import json, os, math, sys
from matplotlib.path import Path
import numpy as np
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); DER=os.path.join(ROOT,'data','derived')
det=json.load(open(os.path.join(DER,'features.geojson')))['features']
osm=json.load(open(os.path.join(DER,'osm_features.geojson')))['features']
S,W,N,E=36.0575324,139.3266714,36.0749598,139.3453061   # おおむらさき ポリゴンbbox
def inb(lng,lat): return S<=lat<=N and W<=lng<=E
def centroid(ring):
    xs=[p[0] for p in ring]; ys=[p[1] for p in ring]; return sum(xs)/len(xs), sum(ys)/len(ys)
def poly(f):
    g=f['geometry']
    if g['type']!='Polygon': return None
    return Path(np.array(g['coordinates'][0]))
osm_cls={'bunker':'sand','green':'green','water':'water','fairway':'fairway'}
truth={c:[] for c in ['sand','green','water','fairway']}
for f in osm:
    t=f['properties']; c=osm_cls.get(t.get('golf') or ('water' if t.get('natural')=='water' else None))
    if not c or f['geometry']['type']!='Polygon': continue
    cx,cy=centroid(f['geometry']['coordinates'][0])
    if inb(cx,cy): truth[c].append((poly(f),(cx,cy)))
dets={c:[] for c in truth}
for f in det:
    c=f['properties']['class']; cx,cy=centroid(f['geometry']['coordinates'][0])
    if inb(cx,cy): dets[c].append((poly(f),(cx,cy),f['properties']['area_m2']))
rep={}
for c in truth:
    T=truth[c]; D=dets[c]
    if not T: rep[c]={'truth':0,'det':len(D)}; continue
    # 再現率: 真ポリゴンの重心を含む検出があるか / 適合率: 検出重心が真ポリゴン内か
    rec=sum(1 for tp,tc in T if any(dp.contains_point(tc) for dp,_,_ in D))
    prec=sum(1 for dp,dc,_ in D if any(tp.contains_point(dc) for tp,_ in T))
    rep[c]={'truth':len(T),'det':len(D),'recall':round(rec/len(T),2),'precision':round(prec/len(D),2) if D else None}
print(json.dumps(rep,indent=1)); json.dump(rep,open(os.path.join(DER,'seg_eval.json'),'w'),indent=1)
