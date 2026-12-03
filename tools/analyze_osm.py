#!/usr/bin/env python3
"""OSMデータの可否判定: ゴルフ場ポリゴン / ホール(golf=hole, ref) / グリーン・ティー・バンカー・池 の有無を集計し、
あればホール単位のGeoJSONに整形する。出力: data/derived/osm_report.json, data/derived/osm_features.geojson"""
import json, os, sys, math
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'data', 'raw', 'osm_golf.json')
OUT = os.path.join(ROOT, 'data', 'derived'); os.makedirs(OUT, exist_ok=True)

def dist(a, b):
    R = 6371008.8; p = math.pi / 180
    dlat = (b[0] - a[0]) * p; dlng = (b[1] - a[1]) * p
    s = math.sin(dlat / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dlng / 2) ** 2
    return 2 * R * math.asin(math.sqrt(s))

def geom_of(el):
    if el['type'] == 'node': return [[el['lon'], el['lat']]]
    if el['type'] == 'way': return [[p['lon'], p['lat']] for p in el.get('geometry', [])]
    if el['type'] == 'relation':
        pts = []
        for m in el.get('members', []):
            pts += [[p['lon'], p['lat']] for p in m.get('geometry', [])]
        return pts
    return []

def main():
    if not os.path.exists(RAW):
        print('no osm file'); sys.exit(1)
    osm = json.load(open(RAW))
    els = osm.get('elements', [])
    rep = {'elements': len(els), 'golf_course': [], 'golf_tags': {}, 'holes': [], 'greens': 0, 'tees': 0, 'bunkers': 0, 'water': 0, 'fairways': 0}
    feats = []
    for el in els:
        t = el.get('tags') or {}
        g = geom_of(el)
        if not g: continue
        if t.get('leisure') == 'golf_course':
            rep['golf_course'].append({'id': el['id'], 'type': el['type'], 'name': t.get('name'), 'tags': t, 'bounds': el.get('bounds')})
        if 'golf' in t:
            rep['golf_tags'][t['golf']] = rep['golf_tags'].get(t['golf'], 0) + 1
        k = t.get('golf')
        if k == 'hole':
            # 通常は ティー→グリーン の線(way)。ref=ホール番号, par, handicap, name
            length = sum(dist((g[i][1], g[i][0]), (g[i + 1][1], g[i + 1][0])) for i in range(len(g) - 1)) if len(g) > 1 else 0
            rep['holes'].append({'id': el['id'], 'ref': t.get('ref'), 'name': t.get('name'), 'par': t.get('par'), 'handicap': t.get('handicap'),
                                 'dist': t.get('dist'), 'length_m': round(length), 'start': g[0][::-1], 'end': g[-1][::-1], 'npts': len(g)})
        if k == 'green': rep['greens'] += 1
        if k == 'tee': rep['tees'] += 1
        if k == 'bunker': rep['bunkers'] += 1
        if k == 'fairway': rep['fairways'] += 1
        if k in ('water_hazard', 'lateral_water_hazard', 'penalty_area') or t.get('natural') == 'water': rep['water'] += 1
        geom_type = 'Point' if el['type'] == 'node' else ('Polygon' if len(g) > 3 and g[0] == g[-1] else 'LineString')
        coords = g[0] if geom_type == 'Point' else ([g] if geom_type == 'Polygon' else g)
        feats.append({'type': 'Feature', 'properties': dict(t, osm_id=el['id'], osm_type=el['type']), 'geometry': {'type': geom_type, 'coordinates': coords}})
    rep['holes'].sort(key=lambda h: (h['name'] or '', int(h['ref']) if (h['ref'] or '').isdigit() else 99))
    rep['verdict'] = {
        'course_polygon': bool(rep['golf_course']),
        'hole_lines': len(rep['holes']),
        'hole_numbers': sum(1 for h in rep['holes'] if h['ref']),
        'greens': rep['greens'], 'tees': rep['tees'], 'bunkers': rep['bunkers'], 'water': rep['water'], 'fairways': rep['fairways'],
    }
    json.dump(rep, open(os.path.join(OUT, 'osm_report.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(os.path.join(OUT, 'osm_features.geojson'), 'w'), ensure_ascii=False)
    print(json.dumps(rep['verdict'], ensure_ascii=False))
    for h in rep['holes']: print(h)

if __name__ == '__main__':
    main()
