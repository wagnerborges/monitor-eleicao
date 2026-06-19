import json, os, urllib.request, gzip, unicodedata
from new_map_js import NEW_MAP_JS

with open('c:/projetos/eleicao-2026-monitor/data.json', encoding='utf-8') as f:
    DATA = json.load(f)

DATA_JSON = json.dumps(DATA, ensure_ascii=False)

# ── Load compact section data ──
_sec_path = 'c:/projetos/eleicao-2026-monitor/sections_data_compact.json'
if not os.path.exists(_sec_path):
    import csv
    from collections import defaultdict
    print('Building sections_data_compact.json...')
    _CARGOS = ['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL']
    _CARGO_IDX = {c: i for i,c in enumerate(_CARGOS)}
    _cand_idx = {c: {n: i for i,(n,v) in enumerate(DATA['cargos'][c]['ranking'])} for c in _CARGOS}
    _SPECIAL = {'VOTO BRANCO','VOTO NULO','Voto em Branco','Voto Nulo',''}
    _loc_names, _loc_names_map, _loc_ends, _loc_ends_map = [], {}, [], {}
    def _get_nm(s):
        if s not in _loc_names_map:
            _loc_names_map[s] = len(_loc_names); _loc_names.append(s)
        return _loc_names_map[s]
    def _get_end(s):
        if s not in _loc_ends_map:
            _loc_ends_map[s] = len(_loc_ends); _loc_ends.append(s)
        return _loc_ends_map[s]
    _sections = {}
    with open('c:/projetos/eleicao-2026-monitor/votacao_secao_2022_PI.csv', encoding='latin-1') as _f:
        _r = csv.DictReader(_f, delimiter=';')
        for _row in _r:
            _cand = _row['NM_VOTAVEL']
            if _cand in _SPECIAL: continue
            _cargo = _row['DS_CARGO']
            if _cargo not in _CARGO_IDX: continue
            _m = _row['NM_MUNICIPIO']; _z = int(_row['NR_ZONA']); _s = int(_row['NR_SECAO'])
            _v = int(_row['QT_VOTOS'])
            if _v == 0: continue
            _ci = _CARGO_IDX[_cargo]; _cid = _cand_idx[_cargo].get(_cand, -1)
            if _cid == -1: continue
            _nm_i = _get_nm(_row['NM_LOCAL_VOTACAO']); _end_i = _get_end(_row['DS_LOCAL_VOTACAO_ENDERECO'])
            _nr_l = int(_row['NR_LOCAL_VOTACAO'])
            if _m not in _sections: _sections[_m] = {}
            if _z not in _sections[_m]: _sections[_m][_z] = {}
            if _s not in _sections[_m][_z]: _sections[_m][_z][_s] = [_nr_l, _nm_i, _end_i, [{} for _ in _CARGOS]]
            _sections[_m][_z][_s][3][_ci][_cid] = _v
    _compact = {'locs': _loc_names, 'ends': _loc_ends, 'sec': _sections}
    with open(_sec_path, 'w', encoding='utf-8') as _f:
        json.dump(_compact, _f, ensure_ascii=False, separators=(',', ':'))
    print(f'sections_data_compact.json created ({len(_loc_names):,} locais, {sum(sum(len(z.values()) for z in m.values()) for m in _sections.values()):,} seções)')

with open(_sec_path, encoding='utf-8') as f:
    SECTIONS_JSON = f.read()
print(f'sections_data_compact.json loaded ({len(SECTIONS_JSON)//1024} KB)')

# ── Download IBGE GeoJSON at build time ──
def _fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    resp = urllib.request.urlopen(req, timeout=30)
    raw = resp.read()
    try: raw = gzip.decompress(raw)
    except: pass
    return json.loads(raw.decode('utf-8'))

def _norm(s):
    s = unicodedata.normalize('NFD', s)
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    return s.upper().strip()

print('Downloading IBGE GeoJSON for Piauí municipalities...')
_munis = _fetch('https://servicodados.ibge.gov.br/api/v1/localidades/estados/22/municipios')
_geo   = _fetch('https://servicodados.ibge.gov.br/api/v3/malhas/estados/22?resolucao=5&intrarregiao=municipio&formato=application/vnd.geo+json')

# Build IBGE code -> TSE name map (normalized match)
_tse_norm = {_norm(m): m for m in DATA['municipios']}
_ibge_to_tse = {}
for m in _munis:
    tse = _tse_norm.get(_norm(m['nome']))
    if tse:
        _ibge_to_tse[str(m['id'])] = tse

# Inject TSE name directly into each GeoJSON feature
_matched = 0
for feat in _geo['features']:
    codarea = str(feat['properties'].get('codarea', ''))
    tse = _ibge_to_tse.get(codarea)
    feat['properties']['tse'] = tse  # None if no match
    if tse:
        _matched += 1

print(f'GeoJSON ready: {len(_geo["features"])} features, {_matched} matched to TSE names')
PIMAP_GEOJSON = json.dumps(_geo, ensure_ascii=False, separators=(',', ':'))

# ── Build party data from CSV ──
import csv
from collections import defaultdict

PARTY_MAP = {
    '10': ('REPUBLICANOS',  'REP',   '#0A3D62'),
    '11': ('PP',            'PP',    '#C0392B'),
    '12': ('PDT',           'PDT',   '#E55B13'),
    '13': ('PT',            'PT',    '#CC0000'),
    '14': ('PTB',           'PTB',   '#1565C0'),
    '15': ('MDB',           'MDB',   '#F97316'),
    '16': ('PODEMOS',       'PODE',  '#0284C7'),
    '18': ('REDE',          'REDE',  '#059669'),
    '19': ('PODE',          'PODE',  '#0369A1'),
    '20': ('PSC',           'PSC',   '#16A34A'),
    '21': ('PCB',           'PCB',   '#991B1B'),
    '22': ('PL',            'PL',    '#1B1464'),
    '23': ('CIDADANIA',     'CID',   '#D97706'),
    '25': ('DEM',           'DEM',   '#0891B2'),
    '27': ('DC',            'DC',    '#4D7C0F'),
    '28': ('PRTB',          'PRTB',  '#7C3AED'),
    '29': ('PCdoB',         'PCdoB', '#B91C1C'),
    '30': ('NOVO',          'NOVO',  '#F59E0B'),
    '33': ('PMN',           'PMN',   '#0F766E'),
    '36': ('AGIR',          'AGIR',  '#065F46'),
    '43': ('PV',            'PV',    '#15803D'),
    '44': ('UNIÃO',         'UNIÃO', '#003399'),
    '45': ('PSDB',          'PSDB',  '#2563EB'),
    '50': ('PSOL',          'PSOL',  '#D97706'),
    '51': ('PATRIOTA',      'PAT',   '#6D28D9'),
    '55': ('PSD',           'PSD',   '#0EA5E9'),
    '65': ('PCdoB',         'PCdoB', '#B91C1C'),
    '77': ('SOLIDARIEDADE', 'SD',    '#EA580C'),
    '80': ('UP',            'UP',    '#831843'),
}

def _party_code(cargo, nr_votavel):
    """Extract 2-digit party code from NR_VOTAVEL based on cargo type."""
    nr = nr_votavel.strip()
    if cargo in ('GOVERNADOR',):
        return nr if len(nr) == 2 else None
    elif cargo == 'SENADOR':
        return nr[:2] if len(nr) == 3 else (nr if len(nr) == 2 else None)
    else:  # DEPUTADO FEDERAL (4 digits) / DEPUTADO ESTADUAL (5 digits)
        return nr[:2] if len(nr) >= 2 else None

print('Building party data from CSV...')
_party_votes  = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))   # cargo->party->muni
_party_cands  = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))   # cargo->party->cand
_VOTO_SPECIAL = {'VOTO BRANCO', 'VOTO NULO', 'Voto em Branco', 'Voto Nulo', ''}

with open('c:/projetos/eleicao-2026-monitor/votacao_secao_2022_PI.csv', encoding='latin-1') as _f:
    _r = csv.DictReader(_f, delimiter=';', quotechar='"')
    for _row in _r:
        _nm  = _row['NM_VOTAVEL'].strip()
        _nr  = _row['NR_VOTAVEL'].strip()
        _cgo = _row['DS_CARGO'].strip()
        _mun = _row['NM_MUNICIPIO'].strip()
        _vts = int(_row['QT_VOTOS'])
        if _nm in _VOTO_SPECIAL:
            continue
        _pc = _party_code(_cgo, _nr)
        if not _pc:
            continue
        _party_votes[_cgo][_pc][_mun] += _vts
        # Only count individual candidates (not voto em legenda which has party name as NM_VOTAVEL)
        _is_legenda = (
            (_cgo in ('GOVERNADOR','SENADOR') and len(_nr) < 2) or
            (_cgo not in ('GOVERNADOR','SENADOR') and len(_nr) <= 2)
        )
        if not _is_legenda:
            _party_cands[_cgo][_pc][_nm] += _vts

# Build structured party_data
party_data = {'parties': {}, 'cargos': {}}
for _pc, (_nm, _sg, _cor) in PARTY_MAP.items():
    party_data['parties'][_pc] = {'nome': _nm, 'sigla': _sg, 'cor': _cor}
# Add any unknown codes with defaults
for _cgo in _party_votes:
    for _pc in _party_votes[_cgo]:
        if _pc not in party_data['parties']:
            party_data['parties'][_pc] = {'nome': 'Partido '+_pc, 'sigla': 'P'+_pc, 'cor': '#4b5563'}

for _cgo in _party_votes:
    party_data['cargos'][_cgo] = {}
    for _pc in _party_votes[_cgo]:
        _by_muni = dict(_party_votes[_cgo][_pc])
        _total   = sum(_by_muni.values())
        _cands   = sorted(_party_cands[_cgo][_pc].items(), key=lambda x: -x[1])
        party_data['cargos'][_cgo][_pc] = {
            'total':       _total,
            'by_municipio': _by_muni,
            'candidates':  [[n, v] for n, v in _cands[:60]],
        }

# Municipality winner by cargo (which party got most votes per municipality)
party_data['muni_winner'] = {}
for _cgo in _party_votes:
    party_data['muni_winner'][_cgo] = {}
    for _mun in DATA['municipios']:
        _best_p, _best_v = None, 0
        _mun_total = 0
        for _pc in _party_votes[_cgo]:
            _v = _party_votes[_cgo][_pc].get(_mun, 0)
            _mun_total += _v
            if _v > _best_v:
                _best_v, _best_p = _v, _pc
        if _best_p:
            party_data['muni_winner'][_cgo][_mun] = {
                'party': _best_p, 'votes': _best_v, 'total': _mun_total
            }

PARTY_JSON = json.dumps(party_data, ensure_ascii=False, separators=(',', ':'))
_total_parties = sum(len(party_data['cargos'].get(c, {})) for c in party_data['cargos'])
print(f'Party data ready: {len(party_data["parties"])} parties, {_total_parties} cargo-party combinations')

# ── Compute elected candidates (D'Hondt for deputies, majority for gov/sen) ──
_SEATS = {'GOVERNADOR': 1, 'SENADOR': 1, 'DEPUTADO FEDERAL': 10, 'DEPUTADO ESTADUAL': 30}

def _dhondt(party_totals, n_seats):
    """D'Hondt method: returns {party_code: seats_won}."""
    if not party_totals or n_seats == 0:
        return {}
    alloc = {p: 0 for p in party_totals}
    for _ in range(n_seats):
        best = max(party_totals, key=lambda p: party_totals[p] / (alloc[p] + 1))
        alloc[best] += 1
    return {p: s for p, s in alloc.items() if s > 0}

elected_data = {}
for _cgo, _seats in _SEATS.items():
    _cgo_pd  = party_data['cargos'].get(_cgo, {})
    _ranking = DATA['cargos'][_cgo]['ranking']          # [[name, votes], ...]
    _elected = {'seats': _seats, 'method': '', 'by_party': {}, 'candidates': []}

    if _cgo in ('GOVERNADOR', 'SENADOR'):
        # Majority: winner is top of ranking. Determine their party.
        _elected['method'] = 'majority'
        for _cand_name, _cand_votes in _ranking[:1]:
            _winner_party = None
            for _pc, _pd in _cgo_pd.items():
                if any(c[0] == _cand_name for c in _pd['candidates']):
                    _winner_party = _pc
                    break
            if _winner_party:
                _elected['by_party'][_winner_party] = 1
                _elected['candidates'].append({
                    'name': _cand_name, 'party': _winner_party,
                    'votes': _cand_votes, 'seat': 1
                })
    else:
        # Proportional: D'Hondt on party totals
        _elected['method'] = 'dhondt'
        _party_totals = {pc: pd['total'] for pc, pd in _cgo_pd.items() if pd['total'] > 0}
        _alloc = _dhondt(_party_totals, _seats)
        _elected['by_party'] = _alloc
        _seat_counter = 1
        # Build candidate list: within each party, top candidates in vote order
        _all_elected = []
        for _pc, _ps in _alloc.items():
            _cands = _cgo_pd.get(_pc, {}).get('candidates', [])
            for _i, (_cn, _cv) in enumerate(_cands[:_ps]):
                _all_elected.append({
                    'name': _cn, 'party': _pc,
                    'votes': _cv, 'seat': _seat_counter
                })
                _seat_counter += 1
        # Sort by votes descending for display
        _all_elected.sort(key=lambda x: -x['votes'])
        for _i, _e in enumerate(_all_elected):
            _e['seat'] = _i + 1
        _elected['candidates'] = _all_elected

    elected_data[_cgo] = _elected
    _n = len(_elected['candidates'])
    _np = len(_elected['by_party'])
    print(f'  {_cgo}: {_n} eleitos em {_np} partido(s)')

ELECTED_JSON = json.dumps(elected_data, ensure_ascii=False, separators=(',', ':'))
print('Elected data ready.')

html_parts = []

html_parts.append("""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Dashboard Eleitoral - Piauí 2022</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf-autotable/3.8.2/jspdf.plugin.autotable.min.js"></script>
<style>
:root{--bg:#0f1117;--surface:#1a1d27;--surface2:#22263a;--border:#2e3352;--accent:#4f6ef7;--accent2:#f7934f;--accent3:#4fcf8c;--accent4:#f74f6e;--text:#e8eaf6;--text-muted:#8b93b8;--gold:#ffd700;--silver:#c0c0c0;--bronze:#cd7f32;}
*{box-sizing:border-box;margin:0;padding:0;}
body{background:var(--bg);color:var(--text);font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh;}
.header{background:linear-gradient(135deg,#1a1d27 0%,#12172e 100%);border-bottom:1px solid var(--border);padding:18px 32px;display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:100;}
.header-logo{width:48px;height:48px;background:linear-gradient(135deg,#4f6ef7,#6b4fff);border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:22px;}
.header-title{font-size:1.4rem;font-weight:700;color:#fff;}
.header-sub{font-size:0.82rem;color:var(--text-muted);margin-top:2px;}
.badge{background:linear-gradient(135deg,#4f6ef7,#6b4fff);padding:5px 13px;border-radius:20px;font-size:0.78rem;font-weight:600;color:#fff;}
.badge-green{background:linear-gradient(135deg,#4fcf8c,#2db87c);}
.main{max-width:1600px;margin:0 auto;padding:24px;}
.section{margin-bottom:36px;}
.section-title{font-size:0.85rem;font-weight:700;color:var(--text-muted);text-transform:uppercase;letter-spacing:1.5px;margin-bottom:16px;display:flex;align-items:center;gap:10px;}
.section-title::after{content:'';flex:1;height:1px;background:var(--border);}
.stat-row{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:20px;}
.stat-card{background:var(--surface2);border:1px solid var(--border);border-radius:12px;padding:16px;text-align:center;}
.stat-card .num{font-size:1.7rem;font-weight:800;}
.stat-card .lbl{font-size:0.7rem;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-top:4px;}
.cards-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px;}
.card{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;position:relative;overflow:hidden;transition:transform 0.2s,border-color 0.2s;}
.card:hover{transform:translateY(-2px);border-color:var(--accent);}
.card-bar{position:absolute;top:0;left:0;right:0;height:3px;}
.card-tag{font-size:0.7rem;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:6px;}
.card-winner{font-size:1.05rem;font-weight:700;color:#fff;margin-bottom:2px;line-height:1.3;}
.card-votes{font-size:1.9rem;font-weight:800;margin:8px 0 4px;}
.card-pct{font-size:0.82rem;color:var(--text-muted);}
.card-icon{position:absolute;right:14px;top:14px;font-size:2rem;opacity:0.12;}
.tabs{display:flex;gap:4px;margin-bottom:18px;background:var(--surface);border-radius:12px;padding:4px;width:fit-content;}
.tab{padding:8px 18px;border-radius:8px;border:none;background:transparent;color:var(--text-muted);font-size:0.88rem;font-weight:500;cursor:pointer;transition:all 0.2s;white-space:nowrap;}
.tab.active{background:var(--accent);color:#fff;font-weight:600;}
.tab:hover:not(.active){background:var(--surface2);color:var(--text);}
.tab-panel{display:none;}.tab-panel.active{display:block;}
.grid-2{display:grid;grid-template-columns:1fr 1fr;gap:18px;}
.grid-3{display:grid;grid-template-columns:2fr 1fr;gap:18px;}
.chart-card{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:20px;}
.chart-card h3{font-size:0.82rem;font-weight:600;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.5px;margin-bottom:14px;}
.ranking-list{list-style:none;}
.ri{display:flex;align-items:center;gap:10px;padding:9px 0;border-bottom:1px solid var(--border);}
.ri:last-child{border:none;}
.ri-num{font-size:0.78rem;font-weight:700;color:var(--text-muted);width:22px;text-align:right;flex-shrink:0;}
.ri-num.gold{color:var(--gold);}.ri-num.silver{color:var(--silver);}.ri-num.bronze{color:var(--bronze);}
.ri-name{flex:1;font-size:0.85rem;font-weight:500;}
.ri-bar-wrap{width:100px;background:var(--surface2);border-radius:4px;height:5px;flex-shrink:0;}
.ri-bar{height:5px;border-radius:4px;}
.ri-votes{font-size:0.82rem;font-weight:700;width:85px;text-align:right;flex-shrink:0;}
.ri-pct{font-size:0.72rem;color:var(--text-muted);width:42px;text-align:right;flex-shrink:0;}
.compare-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px;}
.compare-controls{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px;margin-bottom:22px;align-items:end;}
.fg{display:flex;flex-direction:column;gap:6px;}
.fg label{font-size:0.78rem;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);}
select{background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:9px 12px;color:var(--text);font-size:0.88rem;cursor:pointer;width:100%;}
select:focus{outline:none;border-color:var(--accent);}
.compare-header{display:grid;grid-template-columns:1fr auto 1fr;gap:14px;margin-bottom:18px;text-align:center;}
.cand-card{background:var(--surface2);border-radius:12px;padding:16px;}
.cand-name{font-size:0.98rem;font-weight:700;margin-bottom:6px;}
.cand-votes{font-size:1.7rem;font-weight:800;}
.cand-pct{font-size:0.82rem;color:var(--text-muted);}
.vs{display:flex;align-items:center;justify-content:center;font-size:1.1rem;font-weight:900;color:var(--text-muted);}
.wins-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;}
.wins-col h4{font-size:0.78rem;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:8px;padding-bottom:8px;border-bottom:1px solid var(--border);}
.wi{display:flex;justify-content:space-between;align-items:center;padding:5px 8px;border-radius:6px;margin-bottom:3px;font-size:0.8rem;}
.wi.a{background:rgba(79,110,247,0.1);}.wi.b{background:rgba(247,147,79,0.1);}
.muni-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px;}
.zone-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px;}
.ht{width:100%;border-collapse:collapse;font-size:0.8rem;}
.ht th{background:var(--surface2);padding:8px 10px;text-align:left;font-size:0.72rem;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);font-weight:600;border-bottom:1px solid var(--border);}
.ht td{padding:7px 10px;border-bottom:1px solid rgba(46,51,82,0.4);}
.ht tr:hover td{background:var(--surface2);}
.wa{color:#4f6ef7;font-weight:700;}.wb{color:#f7934f;font-weight:700;}
.scroll{max-height:360px;overflow-y:auto;padding-right:2px;}
.scroll::-webkit-scrollbar{width:3px;}
.scroll::-webkit-scrollbar-track{background:var(--surface2);}
.scroll::-webkit-scrollbar-thumb{background:var(--border);border-radius:2px;}
.hidden{display:none!important;}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block;}
.insights{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;}
footer{text-align:center;padding:28px;color:var(--text-muted);font-size:0.78rem;border-top:1px solid var(--border);margin-top:40px;}
@media(max-width:860px){.grid-2,.grid-3{grid-template-columns:1fr;}.stat-row{grid-template-columns:repeat(2,1fr);}.compare-controls{grid-template-columns:1fr;}.wins-grid{grid-template-columns:1fr;}}
.muni-stats-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px;}
.ms-legend{display:inline-flex;align-items:center;gap:4px;font-size:0.75rem;color:var(--text-muted);margin-right:8px;}
.ms-cargo-panel{background:var(--surface2);border:1px solid var(--border);border-radius:14px;padding:20px;}
.ms-cargo-title{font-size:0.82rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:16px;display:flex;align-items:center;gap:8px;}
.ms-stat-cards{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:16px;}
.ms-stat{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:12px;text-align:center;}
.ms-stat .ms-label{font-size:0.68rem;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-bottom:4px;}
.ms-stat .ms-val{font-size:1.1rem;font-weight:800;}
.ms-stat .ms-name{font-size:0.72rem;color:var(--text-muted);margin-top:3px;line-height:1.3;}
.ms-top5{list-style:none;margin-bottom:14px;}
.ms-item{display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid rgba(46,51,82,0.5);}
.ms-item:last-child{border:none;}
.ms-medal{font-size:1rem;width:20px;text-align:center;flex-shrink:0;}
.ms-iname{flex:1;font-size:0.83rem;font-weight:500;}
.ms-ibar-wrap{width:90px;background:rgba(255,255,255,0.05);border-radius:3px;height:5px;flex-shrink:0;}
.ms-ibar{height:5px;border-radius:3px;}
.ms-ivotes{font-size:0.82rem;font-weight:700;width:70px;text-align:right;flex-shrink:0;}
.ms-ipct{font-size:0.7rem;color:var(--text-muted);width:38px;text-align:right;flex-shrink:0;}
.ms-last{display:flex;align-items:center;justify-content:space-between;background:rgba(247,79,110,0.08);border:1px solid rgba(247,79,110,0.2);border-radius:8px;padding:10px 12px;font-size:0.82rem;margin-top:2px;}
.ms-last-label{color:#f74f6e;font-weight:600;font-size:0.72rem;text-transform:uppercase;letter-spacing:0.5px;}
.ms-cargos-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px;}
/* ── INSIGHTS POR CANDIDATO ── */
.insight-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px;}
.ic-controls{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:28px;}
.ic-hero{display:grid;grid-template-columns:auto 1fr auto;gap:20px;align-items:center;background:var(--surface2);border-radius:14px;padding:20px 24px;margin-bottom:24px;border-left:4px solid var(--accent);}
.ic-hero-rank{font-size:3rem;font-weight:900;line-height:1;}
.ic-hero-name{font-size:1.3rem;font-weight:700;color:#fff;margin-bottom:4px;}
.ic-hero-cargo{font-size:0.78rem;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);}
.ic-hero-stats{display:flex;flex-direction:column;gap:6px;text-align:right;}
.ic-hero-votes{font-size:1.6rem;font-weight:800;}
.ic-hero-pct{font-size:0.82rem;color:var(--text-muted);}
.ic-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px;margin-bottom:20px;}
.ic-panel{background:var(--surface2);border:1px solid var(--border);border-radius:14px;padding:18px;}
.ic-panel-title{font-size:0.78rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:14px;display:flex;align-items:center;gap:7px;}
.ic-item{display:flex;align-items:center;gap:10px;padding:8px 0;border-bottom:1px solid rgba(46,51,82,0.5);}
.ic-item:last-child{border:none;}
.ic-item-num{font-size:0.75rem;font-weight:700;color:var(--text-muted);width:18px;text-align:right;flex-shrink:0;}
.ic-item-name{flex:1;font-size:0.82rem;font-weight:500;}
.ic-item-bar-wrap{width:80px;background:rgba(255,255,255,0.04);border-radius:3px;height:4px;flex-shrink:0;}
.ic-item-bar{height:4px;border-radius:3px;}
.ic-item-val{font-size:0.8rem;font-weight:700;width:60px;text-align:right;flex-shrink:0;}
.ic-item-sub{font-size:0.7rem;color:var(--text-muted);width:44px;text-align:right;flex-shrink:0;}
.ic-tag{display:inline-block;padding:2px 8px;border-radius:20px;font-size:0.68rem;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;margin-left:6px;}
.tag-green{background:rgba(79,207,140,0.15);color:#4fcf8c;}
.tag-yellow{background:rgba(251,191,36,0.15);color:#fbbf24;}
.tag-red{background:rgba(247,79,110,0.15);color:#f74f6e;}
.tag-blue{background:rgba(79,110,247,0.15);color:#4f6ef7;}
.tag-orange{background:rgba(247,147,79,0.15);color:#f7934f;}
.ic-rival-item{display:flex;align-items:flex-start;gap:10px;padding:10px 12px;background:var(--surface);border-radius:10px;margin-bottom:8px;}
.ic-rival-item:last-child{margin:0;}
.ic-rival-muni{font-size:0.85rem;font-weight:600;margin-bottom:3px;}
.ic-rival-name{font-size:0.8rem;color:var(--accent2);font-weight:500;}
.ic-rival-diff{font-size:0.75rem;color:var(--text-muted);}
.ic-rival-icon{font-size:1.2rem;flex-shrink:0;margin-top:1px;}
.ic-recom-item{display:flex;align-items:flex-start;gap:12px;padding:12px 14px;border-radius:10px;margin-bottom:8px;border:1px solid;}
.ic-recom-item:last-child{margin:0;}
.recom-hot{background:rgba(79,207,140,0.07);border-color:rgba(79,207,140,0.25);}
.recom-med{background:rgba(251,191,36,0.07);border-color:rgba(251,191,36,0.25);}
.recom-low{background:rgba(247,147,79,0.07);border-color:rgba(247,147,79,0.2);}
.ic-recom-body{flex:1;}
.ic-recom-muni{font-size:0.88rem;font-weight:700;margin-bottom:4px;}
.ic-recom-text{font-size:0.78rem;color:var(--text-muted);line-height:1.5;}
.ic-recom-badge{font-size:0.7rem;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;margin-top:5px;}
.ic-summary-block{background:linear-gradient(135deg,rgba(79,110,247,0.08),rgba(107,79,255,0.05));border:1px solid rgba(79,110,247,0.2);border-radius:14px;padding:20px;margin-bottom:20px;}
.ic-summary-title{font-size:0.8rem;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:#4f6ef7;margin-bottom:12px;}
.ic-summary-text{font-size:0.88rem;line-height:1.7;color:var(--text-muted);}
.ic-summary-text strong{color:var(--text);}
.ic-metrics-row{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:20px;}
.ic-metric{background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:12px;text-align:center;}
.ic-metric .ic-m-val{font-size:1.3rem;font-weight:800;margin-bottom:3px;}
.ic-metric .ic-m-lbl{font-size:0.68rem;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);}
.ic-zone-row{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:16px;}
.ic-placeholder{text-align:center;padding:48px 20px;color:var(--text-muted);font-size:0.9rem;}
.ic-placeholder .ic-ph-icon{font-size:2.5rem;margin-bottom:12px;}
.score-bar{height:8px;border-radius:4px;background:var(--surface2);margin-top:6px;overflow:hidden;}
.score-fill{height:8px;border-radius:4px;transition:width 0.6s ease;}
/* ── MAPA ELEITORAL ── */
.map-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;overflow:hidden;}
.map-top{display:flex;align-items:center;gap:12px;padding:16px 20px;border-bottom:1px solid var(--border);flex-wrap:wrap;background:var(--surface2);}
.map-tabs{display:flex;gap:3px;background:var(--bg);border-radius:10px;padding:3px;}
.map-tab{padding:7px 16px;border-radius:7px;border:none;background:transparent;color:var(--text-muted);font-size:0.82rem;font-weight:500;cursor:pointer;transition:all 0.18s;white-space:nowrap;}
.map-tab.active{background:var(--accent);color:#fff;font-weight:600;}
.map-tab:hover:not(.active){background:var(--surface);color:var(--text);}
.map-mode-btn{padding:7px 14px;border-radius:7px;border:1px solid var(--border);background:transparent;color:var(--text-muted);font-size:0.8rem;font-weight:500;cursor:pointer;transition:all 0.18s;white-space:nowrap;}
.map-mode-btn.active{background:var(--surface);border-color:var(--accent);color:#4f6ef7;font-weight:600;}
.map-layout{display:grid;grid-template-columns:1fr 360px;min-height:560px;}
#pimap{height:560px;background:#0f1117;}
.map-drill{border-left:1px solid var(--border);overflow-y:auto;max-height:560px;background:var(--surface);}
.map-drill-inner{padding:20px;}
.map-drill-close{float:right;background:none;border:none;color:var(--text-muted);cursor:pointer;font-size:1.3rem;line-height:1;padding:0;}
.map-drill-close:hover{color:var(--text);}
.map-bottom{padding:14px 20px;border-top:1px solid var(--border);background:var(--surface2);display:flex;flex-wrap:wrap;gap:10px;align-items:center;}
.map-legend-item{display:flex;align-items:center;gap:5px;font-size:0.75rem;color:var(--text-muted);}
.map-leg-swatch{width:13px;height:13px;border-radius:3px;flex-shrink:0;}
.map-stat-pill{background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:4px 12px;font-size:0.75rem;color:var(--text-muted);}
.map-loading{display:flex;flex-direction:column;align-items:center;justify-content:center;height:560px;gap:14px;color:var(--text-muted);font-size:0.9rem;}
.map-spinner{width:36px;height:36px;border:3px solid var(--border);border-top-color:var(--accent);border-radius:50%;animation:spin 0.8s linear infinite;}
@keyframes spin{to{transform:rotate(360deg);}}
.map-cand-sel{display:flex;align-items:center;gap:8px;margin-left:auto;}
.map-tooltip{background:#1a1d27!important;border:1px solid #2e3352!important;border-radius:8px!important;box-shadow:0 4px 20px rgba(0,0,0,0.5)!important;padding:10px 14px!important;font-family:'Segoe UI',sans-serif!important;font-size:12px!important;color:#e8eaf6!important;}
.leaflet-popup-content-wrapper{background:#1a1d27;border:1px solid #2e3352;border-radius:12px;color:#e8eaf6;}
.leaflet-popup-tip{background:#1a1d27;}
.muni-bar-row{display:flex;align-items:center;gap:8px;padding:7px 0;border-bottom:1px solid rgba(46,51,82,0.4);}
.muni-bar-row:last-child{border:none;}
.map-no-drill{display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;color:var(--text-muted);font-size:0.85rem;padding:30px;text-align:center;}
.heat-scale{display:flex;align-items:center;gap:6px;margin-left:8px;}
.heat-scale-bar{height:10px;width:120px;border-radius:5px;}
@media(max-width:900px){.map-layout{grid-template-columns:1fr;}.map-drill{border-left:none;border-top:1px solid var(--border);max-height:400px;}}
/* ── ANÁLISE INDIVIDUAL ── */
.ai-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px;}
.ai-controls{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:24px;}
.ai-kpi-row{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:20px;}
.ai-kpi{background:var(--surface2);border:1px solid var(--border);border-radius:12px;padding:16px;position:relative;overflow:hidden;}
.ai-kpi-label{font-size:0.68rem;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-bottom:6px;}
.ai-kpi-val{font-size:1.5rem;font-weight:800;margin-bottom:3px;line-height:1.1;}
.ai-kpi-sub{font-size:0.72rem;color:var(--text-muted);line-height:1.4;}
.ai-kpi-accent{position:absolute;top:0;left:0;right:0;height:3px;}
.ai-top5-item{display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid rgba(46,51,82,0.4);}
.ai-top5-item:last-child{border:none;}
.ai-muni-drill{background:var(--surface2);border:1px solid var(--border);border-radius:14px;padding:20px;margin-bottom:20px;}
.swot-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;}
.swot-cell{border-radius:14px;padding:20px;}
.swot-s{background:rgba(79,207,140,0.07);border:1px solid rgba(79,207,140,0.22);}
.swot-w{background:rgba(247,79,110,0.07);border:1px solid rgba(247,79,110,0.22);}
.swot-o{background:rgba(79,110,247,0.07);border:1px solid rgba(79,110,247,0.22);}
.swot-t{background:rgba(251,191,36,0.07);border:1px solid rgba(251,191,36,0.22);}
.swot-title{font-size:0.78rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:14px;display:flex;align-items:center;gap:8px;}
.swot-item{display:flex;align-items:flex-start;gap:8px;padding:7px 0;border-bottom:1px solid rgba(255,255,255,0.04);font-size:0.82rem;line-height:1.5;color:var(--text-muted);}
.swot-item:last-child{border:none;}
.swot-bullet{width:6px;height:6px;border-radius:50%;flex-shrink:0;margin-top:6px;}
@media(max-width:860px){.ai-kpi-row{grid-template-columns:repeat(2,1fr);}.swot-grid{grid-template-columns:1fr;}.ai-controls{grid-template-columns:1fr;}}
/* ── ANÁLISE POR PARTIDO ── */
.party-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px;}
.party-tabs-wrap{display:flex;gap:4px;margin-bottom:20px;background:var(--surface2);border-radius:12px;padding:4px;width:fit-content;}
.party-badge{display:inline-flex;align-items:center;justify-content:center;width:44px;height:44px;border-radius:10px;font-size:0.78rem;font-weight:800;color:#fff;flex-shrink:0;letter-spacing:0.3px;}
.party-badge-lg{width:52px;height:52px;border-radius:12px;font-size:0.9rem;}
.party-row{display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid rgba(46,51,82,0.4);}
.party-row:last-child{border:none;}
.party-rank{font-size:0.75rem;font-weight:700;color:var(--text-muted);width:20px;text-align:right;flex-shrink:0;}
.party-name-col{flex:1;min-width:0;}
.party-name-main{font-size:0.88rem;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.party-name-sub{font-size:0.7rem;color:var(--text-muted);margin-top:1px;}
.party-bar-wrap{width:100px;background:rgba(255,255,255,0.05);border-radius:3px;height:5px;flex-shrink:0;}
.party-bar{height:5px;border-radius:3px;}
.party-votes-col{font-size:0.82rem;font-weight:700;width:72px;text-align:right;flex-shrink:0;}
.party-pct-col{font-size:0.7rem;color:var(--text-muted);width:40px;text-align:right;flex-shrink:0;}
.party-kpi-row{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:20px;}
.party-kpi{background:var(--surface2);border:1px solid var(--border);border-radius:12px;padding:16px;position:relative;overflow:hidden;}
.party-kpi-accent{position:absolute;top:0;left:0;right:0;height:3px;}
.party-kpi-label{font-size:0.68rem;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-bottom:6px;}
.party-kpi-val{font-size:1.5rem;font-weight:800;line-height:1.1;margin-bottom:3px;}
.party-kpi-sub{font-size:0.72rem;color:var(--text-muted);line-height:1.4;}
.party-detail-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:20px;}
.party-detail-panel{background:var(--surface2);border:1px solid var(--border);border-radius:14px;padding:18px;}
.party-detail-title{font-size:0.75rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;margin-bottom:14px;color:var(--text-muted);display:flex;align-items:center;gap:7px;}
.party-muni-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:6px;max-height:340px;overflow-y:auto;padding-right:2px;}
.party-muni-card{background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:9px 10px;cursor:default;}
.party-muni-card:hover{border-color:var(--accent);}
.party-muni-name{font-size:0.74rem;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:3px;}
.party-muni-votes{font-size:0.88rem;font-weight:800;}
.party-muni-pct{font-size:0.66rem;color:var(--text-muted);margin-top:2px;}
.party-overview-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px;}
.party-ov-card{background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:12px;display:flex;align-items:center;gap:10px;}
.party-ov-info{min-width:0;}
.party-ov-name{font-size:0.8rem;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.party-ov-votes{font-size:0.75rem;color:var(--text-muted);margin-top:2px;}
.party-cand-item{display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid rgba(46,51,82,0.4);}
.party-cand-item:last-child{border:none;}
@media(max-width:860px){.party-kpi-row{grid-template-columns:repeat(2,1fr);}.party-detail-grid{grid-template-columns:1fr;}}
/* ── CANDIDATOS ELEITOS ── */
.elected-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px;}
.elected-summary-row{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:24px;}
.elected-summary-card{border-radius:14px;padding:18px;position:relative;overflow:hidden;border:1px solid;}
.elected-matrix{background:var(--surface2);border:1px solid var(--border);border-radius:14px;overflow:hidden;margin-bottom:24px;}
.elected-matrix table{width:100%;border-collapse:collapse;font-size:0.82rem;}
.elected-matrix th{background:rgba(79,110,247,0.1);padding:10px 12px;text-align:left;font-size:0.72rem;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);font-weight:600;border-bottom:1px solid var(--border);}
.elected-matrix th.cargo-col{text-align:center;}
.elected-matrix td{padding:9px 12px;border-bottom:1px solid rgba(46,51,82,0.35);}
.elected-matrix tr:last-child td{border:none;}
.elected-matrix tr:hover td{background:rgba(79,110,247,0.04);}
.elected-seat-pill{display:inline-flex;align-items:center;justify-content:center;min-width:28px;height:22px;border-radius:6px;font-size:0.75rem;font-weight:700;padding:0 6px;}
.elected-cargo-panel{margin-bottom:20px;}
.elected-cargo-header{display:flex;align-items:center;gap:12px;padding:14px 18px;background:var(--surface2);border-radius:12px 12px 0 0;border:1px solid var(--border);border-bottom:none;}
.elected-cargo-body{border:1px solid var(--border);border-radius:0 0 12px 12px;overflow:hidden;}
.elected-cand-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:1px;background:var(--border);}
.elected-cand-card{background:var(--surface2);padding:14px 16px;display:flex;align-items:center;gap:12px;transition:background 0.15s;}
.elected-cand-card:hover{background:var(--surface);}
.elected-cand-num{font-size:1.1rem;font-weight:900;color:var(--text-muted);width:28px;text-align:center;flex-shrink:0;}
.elected-cand-info{flex:1;min-width:0;}
.elected-cand-name{font-size:0.85rem;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:3px;}
.elected-cand-votes{font-size:0.72rem;color:var(--text-muted);}
.elected-chart-row{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:0;}
@media(max-width:860px){.elected-summary-row{grid-template-columns:repeat(2,1fr);}.elected-chart-row{grid-template-columns:1fr;}.elected-cand-grid{grid-template-columns:1fr;}}
/* ── MAPA DE ZONAS ── */
#zmap-leaflet{height:560px;background:#0f1117;}
.zmap-legend-wrap{display:flex;flex-wrap:wrap;gap:6px;align-items:center;flex:1;}
/* ── DRILL-DOWN SEÇÃO ── */
.sdrll-box{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px;}
.sdrll-controls{display:flex;gap:14px;flex-wrap:wrap;align-items:flex-end;margin-bottom:18px;}
.sdrll-breadcrumb{font-size:0.85rem;color:var(--text-muted);margin-bottom:14px;display:flex;align-items:center;gap:6px;flex-wrap:wrap;}
.sdrll-bc-back{color:var(--accent);cursor:pointer;font-weight:600;}
.sdrll-bc-back:hover{text-decoration:underline;}
.sdrll-bc-sep{color:var(--border);}
.sdrll-bc-active{font-weight:700;color:var(--text);}
.sdrll-zcard{background:var(--surface2);border:1px solid var(--border);border-radius:12px;padding:14px 16px;cursor:pointer;transition:all 0.18s;}
.sdrll-zcard:hover{border-color:var(--accent4);transform:translateY(-2px);box-shadow:0 4px 14px rgba(247,79,110,0.18);}
.sdrll-zcard-header{font-size:0.92rem;font-weight:700;color:var(--accent);padding-bottom:8px;margin-bottom:8px;border-bottom:1px solid var(--border);}
.sdrll-zcard-stat{display:flex;justify-content:space-between;align-items:center;font-size:0.82rem;margin-bottom:4px;}
.sdrll-zcard-stat .lbl{color:var(--text-muted);font-size:0.76rem;}
.sdrll-zcard-leader{font-size:0.78rem;color:var(--gold);margin-top:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.sdrll-zcard-cand{font-size:0.77rem;color:var(--accent4);margin-top:3px;font-weight:600;}
.sdrll-zone-summary{display:flex;gap:0;flex-wrap:wrap;margin-bottom:18px;background:var(--surface2);border:1px solid var(--border);border-radius:12px;overflow:hidden;}
.sdrll-zstat{display:flex;flex-direction:column;gap:3px;padding:14px 18px;border-right:1px solid var(--border);}
.sdrll-zstat:last-child{border-right:none;}
.sdrll-zstat b{font-size:1.15rem;font-weight:800;color:var(--text);}
.sdrll-zstat span{font-size:0.68rem;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);}
.sdrll-sec-card{background:var(--surface2);border:1px solid var(--border);border-radius:12px;padding:14px;}
.sdrll-sec-card:hover{border-color:var(--border);}
.sdrll-sec-header{display:flex;align-items:center;gap:8px;margin-bottom:5px;}
.sdrll-sec-num{font-size:0.72rem;font-weight:700;color:var(--accent);background:rgba(79,110,247,0.12);border-radius:4px;padding:2px 7px;flex-shrink:0;}
.sdrll-sec-local{font-size:0.82rem;font-weight:600;color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.sdrll-sec-addr{font-size:0.73rem;color:var(--text-muted);margin-bottom:9px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.sdrll-sec-row{display:flex;align-items:center;gap:7px;font-size:0.8rem;padding:2px 0;}
.sdrll-sec-row.sdrll-my{background:rgba(247,79,110,0.07);border-radius:5px;padding:3px 6px;margin:0 -6px;}
.sdrll-badge{font-size:0.65rem;font-weight:700;padding:2px 6px;border-radius:3px;flex-shrink:0;white-space:nowrap;}
.sdrll-gold{background:rgba(253,215,0,0.18);color:var(--gold);}
.sdrll-red{background:rgba(247,79,110,0.15);color:var(--accent4);}
.sdrll-blue{background:rgba(79,207,140,0.15);color:var(--accent3);}
.sdrll-sec-name{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text);}
.sdrll-sec-pct{font-size:0.7rem;color:var(--text-muted);min-width:36px;text-align:right;flex-shrink:0;}
.sdrll-sec-divider{height:1px;background:rgba(46,51,82,0.45);margin:8px 0;}
.sdrll-mini-row{display:flex;align-items:center;gap:5px;font-size:0.72rem;padding:2px 0;}
/* ── PDF EXPORT ── */
.btn-pdf{display:inline-flex;align-items:center;gap:7px;padding:8px 18px;background:linear-gradient(135deg,#dc2626,#b91c1c);border:none;border-radius:8px;color:#fff;font-size:0.83rem;font-weight:600;cursor:pointer;transition:all 0.2s;letter-spacing:0.3px;white-space:nowrap;}
.btn-pdf:hover{transform:translateY(-1px);box-shadow:0 4px 14px rgba(220,38,38,0.45);}
.btn-pdf:active{transform:translateY(0);box-shadow:none;}
.pdf-export-bar{display:flex;justify-content:flex-end;padding:14px 0 2px;gap:10px;}
</style>
</head>
<body>
<header class="header">
  <div style="display:flex;align-items:center;gap:14px;">
    <div class="header-logo">🗳️</div>
    <div>
      <div class="header-title">Dashboard Eleitoral &middot; Piauí 2022</div>
      <div class="header-sub">Eleições Gerais Estaduais &middot; 2 de outubro de 2022 &middot; 224 municípios &middot; 74 zonas eleitorais</div>
    </div>
  </div>
  <div style="display:flex;gap:8px;">
    <span class="badge">1º Turno</span>
    <span class="badge badge-green">Estado do Piauí</span>
  </div>
</header>

<main class="main">

<section class="section">
  <div class="section-title">Visão Geral</div>
  <div class="stat-row">
    <div class="stat-card"><div class="num" style="color:#4f6ef7">2.114.006</div><div class="lbl">Total de Votos Apurados</div></div>
    <div class="stat-card"><div class="num" style="color:#4fcf8c">224</div><div class="lbl">Municípios</div></div>
    <div class="stat-card"><div class="num" style="color:#f7934f">74</div><div class="lbl">Zonas Eleitorais</div></div>
    <div class="stat-card"><div class="num" style="color:#f74f6e">4</div><div class="lbl">Cargos em Disputa</div></div>
  </div>
  <div class="cards-grid" id="winner-cards"></div>
</section>

<section class="section">
  <div class="section-title">Análise por Cargo</div>
  <div class="tabs" id="cargo-tabs">
    <button class="tab active" data-cargo="GOVERNADOR">👑 Governador</button>
    <button class="tab" data-cargo="SENADOR">🏛️ Senador</button>
    <button class="tab" data-cargo="DEPUTADO FEDERAL">🇧🇷 Dep. Federal</button>
    <button class="tab" data-cargo="DEPUTADO ESTADUAL">📋 Dep. Estadual</button>
  </div>
  <div id="cargo-panels"></div>
</section>

<section class="section">
  <div class="section-title">⚔️ Comparativo entre Candidatos</div>
  <div class="compare-box">
    <div class="compare-controls">
      <div class="fg"><label>Cargo</label>
        <select id="cmp-cargo" onchange="updateCmpCandidates()">
          <option value="GOVERNADOR">Governador</option>
          <option value="SENADOR">Senador</option>
          <option value="DEPUTADO FEDERAL">Deputado Federal</option>
          <option value="DEPUTADO ESTADUAL">Deputado Estadual</option>
        </select>
      </div>
      <div class="fg"><label>Candidato A <span class="dot" style="background:#4f6ef7"></span></label>
        <select id="cmp-a" onchange="runComparison()"></select>
      </div>
      <div class="fg"><label>Candidato B <span class="dot" style="background:#f7934f"></span></label>
        <select id="cmp-b" onchange="runComparison()"></select>
      </div>
    </div>
    <div id="compare-results"></div>
  </div>
</section>

<section class="section">
  <div class="section-title">🏙️ Análise por Município</div>
  <div class="muni-box">
    <div style="display:flex;gap:14px;align-items:flex-end;flex-wrap:wrap;">
      <div class="fg" style="flex:1;min-width:200px;"><label>Município</label>
        <select id="muni-select" onchange="updateMuni()"><option value="">-- Selecione --</option></select>
      </div>
      <div class="fg" style="min-width:200px;"><label>Cargo</label>
        <select id="muni-cargo" onchange="updateMuni()">
          <option value="all">Todos</option>
          <option value="GOVERNADOR">Governador</option>
          <option value="SENADOR">Senador</option>
          <option value="DEPUTADO FEDERAL">Dep. Federal</option>
          <option value="DEPUTADO ESTADUAL">Dep. Estadual</option>
        </select>
      </div>
    </div>
    <div id="muni-results" class="hidden" style="margin-top:20px;"></div>
    <div id="muni-pdf-area" class="hidden pdf-export-bar">
      <button class="btn-pdf" onclick="exportMuniPDF('muni-select')">📄 Exportar PDF do Município</button>
    </div>
  </div>
</section>

<section class="section">
  <div class="section-title">📊 Estatísticas por Município</div>
  <div class="muni-stats-box">
    <div style="display:flex;gap:14px;align-items:flex-end;flex-wrap:wrap;margin-bottom:24px;">
      <div class="fg" style="flex:1;min-width:220px;"><label>Selecione o Município</label>
        <select id="mstats-select" onchange="renderMuniStats()"><option value="">-- Selecione um município --</option></select>
      </div>
      <div style="display:flex;align-items:center;gap:6px;padding-bottom:2px;">
        <span class="ms-legend"><span class="dot" style="background:#ffd700"></span>1º</span>
        <span class="ms-legend"><span class="dot" style="background:#c0c0c0"></span>2º</span>
        <span class="ms-legend"><span class="dot" style="background:#cd7f32"></span>3º</span>
        <span class="ms-legend"><span class="dot" style="background:#f74f6e"></span>Menos votado</span>
      </div>
    </div>
    <div id="mstats-placeholder" style="text-align:center;padding:40px;color:var(--text-muted);font-size:0.9rem;">
      Selecione um município para ver as estatísticas detalhadas por cargo.
    </div>
    <div id="mstats-results" class="hidden"></div>
    <div id="mstats-pdf-area" class="hidden pdf-export-bar">
      <button class="btn-pdf" onclick="exportMuniPDF('mstats-select')">📄 Exportar PDF do Município</button>
    </div>
  </div>
</section>

<section class="section">
  <div class="section-title">🗺️ Mapa Eleitoral do Piauí</div>
  <div class="map-box">
    <div class="map-top">
      <div class="map-tabs" id="map-cargo-tabs">
        <button class="map-tab active" data-cargo="GOVERNADOR">👑 Governador</button>
        <button class="map-tab" data-cargo="SENADOR">🏛️ Senador</button>
        <button class="map-tab" data-cargo="DEPUTADO FEDERAL">🇧🇷 Dep. Federal</button>
        <button class="map-tab" data-cargo="DEPUTADO ESTADUAL">📋 Dep. Estadual</button>
      </div>
      <div style="display:flex;gap:4px;margin-left:8px;">
        <button class="map-mode-btn active" id="mode-btn-winner" onclick="setMapMode('winner')">🏆 Vencedor</button>
        <button class="map-mode-btn" id="mode-btn-candidate" onclick="setMapMode('candidate')">🔥 Candidato</button>
      </div>
      <div class="map-cand-sel hidden" id="map-cand-wrap">
        <label style="font-size:0.76rem;color:var(--text-muted);font-weight:600;text-transform:uppercase;letter-spacing:0.5px;">Candidato</label>
        <select id="map-cand-sel" style="min-width:220px;" onchange="renderMapLayer()"></select>
      </div>
      <div style="margin-left:auto;display:flex;align-items:center;gap:8px;">
        <div class="map-stat-pill" id="map-stat-coverage">—</div>
        <div class="map-stat-pill" id="map-stat-winner">—</div>
      </div>
    </div>
    <div class="map-layout">
      <div id="pimap">
        <div class="map-loading" id="map-loading">
          <div class="map-spinner"></div>
          <div>Carregando mapa do Piauí...</div>
          <div style="font-size:0.78rem;opacity:0.6">Conectando à base geográfica IBGE</div>
        </div>
      </div>
      <div class="map-drill" id="map-drill">
        <div class="map-no-drill" id="map-no-drill">
          <div style="font-size:2rem;margin-bottom:10px">📍</div>
          <div>Clique em um município<br>para ver os detalhes</div>
        </div>
        <div class="map-drill-inner hidden" id="map-drill-content"></div>
      </div>
    </div>
    <div class="map-bottom">
      <span style="font-size:0.75rem;font-weight:600;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.5px;margin-right:4px;">Legenda:</span>
      <div id="map-legend-items" style="display:flex;flex-wrap:wrap;gap:8px;flex:1;"></div>
      <div id="map-heat-legend" class="hidden" style="display:flex;align-items:center;gap:8px;font-size:0.75rem;color:var(--text-muted);">
        <span>Menos votos</span>
        <div class="heat-scale-bar" id="map-heat-bar"></div>
        <span>Mais votos</span>
      </div>
    </div>
  </div>
</section>

<section class="section">
  <div class="section-title">🧠 Insights por Candidato</div>
  <div class="insight-box">
    <div class="ic-controls">
      <div class="fg"><label>Cargo</label>
        <select id="ic-cargo" onchange="updateIcCandidates()">
          <option value="GOVERNADOR">Governador</option>
          <option value="SENADOR">Senador</option>
          <option value="DEPUTADO FEDERAL">Deputado Federal</option>
          <option value="DEPUTADO ESTADUAL">Deputado Estadual</option>
        </select>
      </div>
      <div class="fg"><label>Candidato</label>
        <select id="ic-candidate" onchange="renderCandidateInsights()"></select>
      </div>
    </div>
    <div id="ic-placeholder" class="ic-placeholder">
      <div class="ic-ph-icon">🧠</div>
      <div>Selecione um candidato para gerar insights preditivos de campanha.</div>
    </div>
    <div id="ic-results" class="hidden"></div>
    <div id="ic-pdf-area" class="hidden pdf-export-bar">
      <button class="btn-pdf" onclick="exportCandidatePDF('ic-cargo','ic-candidate')">📄 Exportar PDF do Candidato</button>
    </div>
  </div>
</section>

<section class="section">
  <div class="section-title">🔍 Análise Individual</div>
  <div class="ai-box">
    <div class="ai-controls">
      <div class="fg"><label>Cargo</label>
        <select id="ai-cargo" onchange="updateAiCandidates()">
          <option value="GOVERNADOR">Governador</option>
          <option value="SENADOR">Senador</option>
          <option value="DEPUTADO FEDERAL">Deputado Federal</option>
          <option value="DEPUTADO ESTADUAL">Deputado Estadual</option>
        </select>
      </div>
      <div class="fg"><label>Candidato</label>
        <select id="ai-candidate" onchange="renderAnaliseIndividual()"></select>
      </div>
    </div>
    <div id="ai-placeholder" class="ic-placeholder">
      <div class="ic-ph-icon">🔍</div>
      <div>Selecione um candidato para ver a análise individual completa com SWOT.</div>
    </div>
    <div id="ai-results" class="hidden">
      <div class="ai-kpi-row" id="ai-kpis"></div>
      <div class="grid-2" style="margin-bottom:20px;">
        <div class="chart-card"><h3>🏆 Top 5 &mdash; Mais Votos por Município</h3><div id="ai-top5-best"></div></div>
        <div class="chart-card"><h3>📉 Top 5 &mdash; Menos Votos por Município</h3><div id="ai-top5-worst"></div></div>
      </div>
      <div class="ai-muni-drill">
        <div style="font-size:0.78rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;color:var(--text-muted);margin-bottom:14px;">📍 Análise por Município</div>
        <div class="fg" style="max-width:340px;">
          <label>Selecione o Município</label>
          <select id="ai-muni-filter" onchange="renderAiMuniDrill()">
            <option value="">-- Selecione um município --</option>
          </select>
        </div>
        <div id="ai-muni-content"></div>
      </div>
      <div>
        <div class="section-title" style="margin-top:4px;">🧩 Matriz SWOT</div>
        <div class="swot-grid" id="ai-swot"></div>
      </div>
      <div id="ai-pdf-area" class="hidden pdf-export-bar">
        <button class="btn-pdf" onclick="exportCandidatePDF('ai-cargo','ai-candidate')">📄 Exportar PDF do Candidato</button>
      </div>
    </div>
  </div>
</section>

<section class="section">
  <div class="section-title">🏅 Candidatos Eleitos por Partido</div>
  <div class="elected-box">

    <!-- Summary cards per cargo -->
    <div class="elected-summary-row" id="elected-summary-cards"></div>

    <!-- Charts row: seats by party (bar) + seat distribution (donut) -->
    <div class="elected-chart-row" style="margin-bottom:24px;">
      <div class="chart-card">
        <h3>Cadeiras por Partido — Visão Geral</h3>
        <div style="height:220px;"><canvas id="elected-bar-chart"></canvas></div>
      </div>
      <div class="chart-card">
        <h3>Distribuição de Cadeiras</h3>
        <div style="height:220px;"><canvas id="elected-donut-chart"></canvas></div>
      </div>
    </div>

    <!-- Matrix: party × cargo -->
    <div style="font-size:0.75rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;color:var(--text-muted);margin-bottom:10px;">Matriz de Cadeiras — Partido × Cargo</div>
    <div class="elected-matrix" style="margin-bottom:24px;">
      <table id="elected-matrix-table">
        <thead>
          <tr>
            <th>Partido</th>
            <th class="cargo-col">👑 Gov.</th>
            <th class="cargo-col">🏛️ Senador</th>
            <th class="cargo-col">🇧🇷 Dep. Fed.</th>
            <th class="cargo-col">📋 Dep. Est.</th>
            <th class="cargo-col">Total</th>
          </tr>
        </thead>
        <tbody id="elected-matrix-body"></tbody>
      </table>
    </div>

    <!-- Tabs per cargo with elected candidates -->
    <div style="font-size:0.75rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;color:var(--text-muted);margin-bottom:14px;">Candidatos Eleitos por Cargo</div>
    <div id="elected-panels"></div>

  </div>
</section>

<section class="section">
  <div class="section-title">🏛️ Análise por Partido</div>
  <div class="party-box">

    <!-- Cargo tabs + overview ranking -->
    <div class="party-tabs-wrap" id="party-cargo-tabs">
      <button class="tab active" data-cargo="GOVERNADOR">👑 Governador</button>
      <button class="tab" data-cargo="SENADOR">🏛️ Senador</button>
      <button class="tab" data-cargo="DEPUTADO FEDERAL">🇧🇷 Dep. Federal</button>
      <button class="tab" data-cargo="DEPUTADO ESTADUAL">📋 Dep. Estadual</button>
    </div>

    <!-- Overview: ranking of parties for selected cargo -->
    <div id="party-overview-wrap" style="margin-bottom:24px;">
      <div style="display:grid;grid-template-columns:1fr 340px;gap:20px;align-items:start;">
        <div>
          <div style="font-size:0.75rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;color:var(--text-muted);margin-bottom:12px;">Ranking de Partidos</div>
          <div id="party-ranking-list"></div>
        </div>
        <div class="chart-card" style="padding:16px;">
          <h3>Distribuição de Votos</h3>
          <div style="height:240px;"><canvas id="party-donut-chart"></canvas></div>
        </div>
      </div>
      <!-- Municipality winner map by party -->
      <div style="margin-top:20px;">
        <div style="font-size:0.75rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;color:var(--text-muted);margin-bottom:12px;">Partido Vencedor por Município</div>
        <div id="party-muni-winner-grid" class="party-overview-grid"></div>
      </div>
    </div>

    <!-- Divider + party deep-dive selector -->
    <div style="border-top:1px solid var(--border);padding-top:22px;margin-bottom:20px;">
      <div style="font-size:0.75rem;font-weight:700;text-transform:uppercase;letter-spacing:0.8px;color:var(--text-muted);margin-bottom:14px;">🔍 Análise Detalhada por Partido</div>
      <div class="fg" style="max-width:340px;">
        <label>Selecione o Partido</label>
        <select id="party-select" onchange="renderPartyDetail()">
          <option value="">-- Selecione --</option>
        </select>
      </div>
    </div>

    <!-- Party detail -->
    <div id="party-detail-placeholder" style="text-align:center;padding:32px 20px;color:var(--text-muted);font-size:0.88rem;">
      <div style="font-size:2rem;margin-bottom:10px;">🏛️</div>
      Selecione um partido para ver a análise completa.
    </div>
    <div id="party-detail" class="hidden">
      <!-- Hero bar -->
      <div id="party-hero" style="margin-bottom:20px;"></div>
      <!-- KPIs -->
      <div class="party-kpi-row" id="party-kpis"></div>
      <!-- Rankings: municipalities + candidates -->
      <div class="party-detail-grid">
        <div class="party-detail-panel">
          <div class="party-detail-title">🏙️ Municípios com Mais Votos</div>
          <div id="party-muni-ranking"></div>
        </div>
        <div class="party-detail-panel">
          <div class="party-detail-title">🧑 Candidatos que Mais Trouxeram Votos</div>
          <div id="party-cand-ranking"></div>
        </div>
      </div>
      <!-- Chart: top municipalities bar -->
      <div class="chart-card" style="margin-bottom:0;">
        <h3>Top 15 Municípios — Votos do Partido</h3>
        <div style="height:260px;"><canvas id="party-muni-chart"></canvas></div>
      </div>
    </div>

  </div>
</section>

<section class="section">
  <div class="section-title">🗺️ Votos por Zona Eleitoral</div>
  <div class="zone-box">
    <div style="display:flex;gap:14px;align-items:flex-end;flex-wrap:wrap;margin-bottom:18px;">
      <div class="fg" style="min-width:200px;"><label>Cargo</label>
        <select id="zone-cargo" onchange="updateZoneCands()">
          <option>GOVERNADOR</option><option>SENADOR</option>
          <option>DEPUTADO FEDERAL</option><option>DEPUTADO ESTADUAL</option>
        </select>
      </div>
      <div class="fg" style="min-width:240px;"><label>Candidato</label>
        <select id="zone-cand" onchange="renderZoneChart()"></select>
      </div>
    </div>
    <div style="height:300px;"><canvas id="zone-chart"></canvas></div>
  </div>
</section>

<section class="section">
  <div class="section-title">🗺️ Mapa de Zonas Eleitorais</div>
  <div class="map-box">
    <div class="map-top" style="flex-wrap:wrap;row-gap:10px;">
      <div class="map-tabs" id="zmap-cargo-tabs">
        <button class="map-tab active" data-cargo="DEPUTADO ESTADUAL" onclick="zmapChangeCargo('DEPUTADO ESTADUAL')">📋 Dep. Estadual</button>
        <button class="map-tab" data-cargo="DEPUTADO FEDERAL"  onclick="zmapChangeCargo('DEPUTADO FEDERAL')">🇧🇷 Dep. Federal</button>
        <button class="map-tab" data-cargo="SENADOR"           onclick="zmapChangeCargo('SENADOR')">🏛️ Senador</button>
        <button class="map-tab" data-cargo="GOVERNADOR"        onclick="zmapChangeCargo('GOVERNADOR')">👑 Governador</button>
      </div>
      <div style="display:flex;gap:4px;margin-left:10px;">
        <button class="map-mode-btn active" id="zmap-mode-btn-zona"  onclick="zmapSetMode('zona')">🎨 Por Zona</button>
        <button class="map-mode-btn"        id="zmap-mode-btn-cand"  onclick="zmapSetMode('candidato')">🔥 Por Candidato</button>
      </div>
      <div id="zmap-cand-wrap" class="hidden" style="display:flex;align-items:center;gap:8px;margin-left:4px;">
        <div class="map-cand-sel">
          <label style="font-size:0.76rem;color:var(--text-muted);font-weight:600;text-transform:uppercase;letter-spacing:0.5px;">Candidato</label>
          <select id="zmap-cand-sel" style="min-width:220px;" onchange="zmapRenderCandLayer()"></select>
        </div>
        <div style="display:flex;gap:4px;align-self:flex-end;padding-bottom:1px;">
          <button class="map-mode-btn active" id="zmap-filter-mais"  onclick="zmapSetCandFilter('mais')">↑ Mais Votos</button>
          <button class="map-mode-btn"        id="zmap-filter-menos" onclick="zmapSetCandFilter('menos')">↓ Menos Votos</button>
        </div>
      </div>
      <div style="margin-left:auto;display:flex;align-items:center;gap:8px;">
        <div class="map-stat-pill" id="zmap-stat-zones">—</div>
        <div class="map-stat-pill" id="zmap-stat-secs">—</div>
        <div class="map-stat-pill" id="zmap-stat-votes">—</div>
      </div>
    </div>
    <div class="map-layout">
      <div id="zmap-leaflet"></div>
      <div class="map-drill" id="zmap-drill-panel">
        <div class="map-drill-inner">
          <div class="map-no-drill" id="zmap-no-drill">
            <div style="font-size:2rem;margin-bottom:10px">🗺️</div>
            <div>Clique em um município<br>para ver os detalhes da zona</div>
          </div>
          <div class="map-drill-inner hidden" id="zmap-drill-content" style="padding:16px"></div>
        </div>
      </div>
    </div>
    <div class="map-bottom">
      <span style="font-size:0.75rem;font-weight:600;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.5px;margin-right:6px;white-space:nowrap;">Zonas:</span>
      <div class="zmap-legend-wrap" id="zmap-legend"></div>
    </div>
  </div>
</section>

<section class="section">
  <div class="section-title">🗳️ Drill-down por Seção Eleitoral</div>
  <div class="sdrll-box">
    <div class="sdrll-controls">
      <div class="fg" style="flex:1;min-width:180px;"><label>Município</label>
        <select id="sdrll-muni" onchange="sdrllSelectMuni()"><option value="">-- Selecione --</option></select>
      </div>
      <div class="fg" style="min-width:200px;"><label>Cargo</label>
        <select id="sdrll-cargo" onchange="sdrllChangeCargo()">
          <option value="DEPUTADO ESTADUAL">Deputado Estadual</option>
          <option value="DEPUTADO FEDERAL">Deputado Federal</option>
          <option value="SENADOR">Senador</option>
          <option value="GOVERNADOR">Governador</option>
        </select>
      </div>
      <div class="fg" style="min-width:240px;"><label>Candidato (opcional)</label>
        <select id="sdrll-cand" onchange="sdrllRefresh()"></select>
      </div>
    </div>
    <div id="sdrll-breadcrumb" class="hidden sdrll-breadcrumb"></div>
    <div id="sdrll-placeholder" style="text-align:center;padding:44px;color:var(--text-muted);font-size:0.9rem;">
      <div style="font-size:2.2rem;margin-bottom:12px;">🗳️</div>
      Selecione um município para explorar zonas, seções e resultados por local de votação.
    </div>
    <div id="sdrll-zona-view" class="hidden"></div>
    <div id="sdrll-secao-view" class="hidden"></div>
  </div>
</section>

<section class="section">
  <div class="section-title">💡 Insights Eleitorais</div>
  <div class="insights" id="insights"></div>
</section>

</main>
<footer>Dashboard Eleitoral Piauí 2022 &middot; Fonte: TSE - Tribunal Superior Eleitoral &middot; Eleições Gerais Estaduais 2022 &middot; 1º Turno</footer>
""")

html_parts.append('<script>const DATA=')
html_parts.append(DATA_JSON)
html_parts.append(';const PARTY=')
html_parts.append(PARTY_JSON)
html_parts.append(';const ELECTED=')
html_parts.append(ELECTED_JSON)
html_parts.append(';const SECTIONS=')
html_parts.append(SECTIONS_JSON)
html_parts.append(""";
const SDRLL_CARGOS=['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL'];
const CARGO_COLORS={'GOVERNADOR':'#4f6ef7','SENADOR':'#4fcf8c','DEPUTADO FEDERAL':'#f7934f','DEPUTADO ESTADUAL':'#f74f6e'};
const CARGO_ICONS={'GOVERNADOR':'👑','SENADOR':'🏛️','DEPUTADO FEDERAL':'🇧🇷','DEPUTADO ESTADUAL':'📋'};
Chart.defaults.color='#8b93b8';
Chart.defaults.borderColor='#2e3352';
Chart.defaults.font.family="'Segoe UI',system-ui,sans-serif";

function fmt(n){return n.toLocaleString('pt-BR');}
function pct(n,t){return((n/t)*100).toFixed(1)+'%';}
function tc(s){return s.split(' ').map(w=>w.charAt(0)+w.slice(1).toLowerCase()).join(' ');}
function sh(s,m=26){return s.length>m?s.slice(0,m)+'…':s;}

// ─── WINNER CARDS ───
function buildWinnerCards(){
  const el=document.getElementById('winner-cards');
  el.innerHTML=['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL'].map(cargo=>{
    const d=DATA.cargos[cargo],t=DATA.totals[cargo];
    const w=d.ranking[0],s=d.ranking[1];
    const tot=t.validos+t.brancos+t.nulos;
    const c=CARGO_COLORS[cargo];
    return `<div class="card">
      <div class="card-bar" style="background:${c}"></div>
      <div class="card-tag">${CARGO_ICONS[cargo]} ${cargo.toLowerCase()}</div>
      <div class="card-winner">${tc(w[0])}</div>
      <div class="card-votes" style="color:${c}">${fmt(w[1])}</div>
      <div class="card-pct">${pct(w[1],tot)} dos votos totais</div>
      <div style="margin-top:10px;padding-top:10px;border-top:1px solid var(--border);font-size:0.78rem;color:var(--text-muted);">
        2º: <span style="color:var(--text)">${tc(s[0])}</span> · ${fmt(s[1])}
      </div>
      <div class="card-icon">${CARGO_ICONS[cargo]}</div>
    </div>`;
  }).join('');
}

// ─── CARGO PANELS ───
const _charts={};
function destroyChart(id){if(_charts[id]){_charts[id].destroy();delete _charts[id];}}

function buildCargoPanels(){
  const cont=document.getElementById('cargo-panels');
  const cargos=['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL'];
  cont.innerHTML=cargos.map(cargo=>{
    const pid=cargo.replace(/ /g,'_');
    return `<div class="tab-panel ${cargo==='GOVERNADOR'?'active':''}" id="panel-${pid}">
      <div class="grid-3" style="margin-bottom:16px;">
        <div class="chart-card">
          <h3>🏆 Ranking Geral</h3>
          <div class="scroll" id="rank-${pid}"></div>
        </div>
        <div style="display:flex;flex-direction:column;gap:14px;">
          <div class="chart-card"><h3>Distribuição dos Votos</h3>
            <div style="height:190px;"><canvas id="donut-${pid}"></canvas></div>
          </div>
          <div class="chart-card"><h3>Estatísticas</h3><div id="stats-${pid}"></div></div>
        </div>
      </div>
      <div class="chart-card" style="margin-bottom:16px;">
        <h3>📊 Top 15 Candidatos</h3>
        <div style="height:320px;"><canvas id="bar-${pid}"></canvas></div>
      </div>
      <div class="chart-card">
        <h3>🗺️ Resultado por Município (Top 25)</h3>
        <div class="scroll" id="heat-${pid}"></div>
      </div>
    </div>`;
  }).join('');
  cargos.forEach(renderCargoPanel);
}

function renderCargoPanel(cargo){
  const pid=cargo.replace(/ /g,'_');
  const d=DATA.cargos[cargo],t=DATA.totals[cargo];
  const c=CARGO_COLORS[cargo];
  const tot=t.validos+t.brancos+t.nulos;
  const top15=d.ranking.slice(0,15);
  const max=d.ranking[0][1];

  // RANKING
  const rankEl=document.getElementById('rank-'+pid);
  rankEl.innerHTML='<ul class="ranking-list">'+d.ranking.slice(0,40).map(([n,v],i)=>{
    const nc=i===0?'gold':i===1?'silver':i===2?'bronze':'';
    return `<li class="ri">
      <span class="ri-num ${nc}">${i+1}</span>
      <span class="ri-name">${tc(n)}</span>
      <div class="ri-bar-wrap"><div class="ri-bar" style="width:${(v/max*100).toFixed(1)}%;background:${c}"></div></div>
      <span class="ri-votes">${fmt(v)}</span>
      <span class="ri-pct">${pct(v,tot)}</span>
    </li>`;
  }).join('')+'</ul>';

  // DONUT
  destroyChart('donut-'+pid);
  _charts['donut-'+pid]=new Chart(document.getElementById('donut-'+pid).getContext('2d'),{
    type:'doughnut',
    data:{labels:['Válidos','Nulos','Brancos'],datasets:[{data:[t.validos,t.nulos,t.brancos],backgroundColor:[c,'#f74f6e','#8b93b8'],borderWidth:0,hoverOffset:4}]},
    options:{responsive:true,maintainAspectRatio:false,cutout:'65%',plugins:{legend:{position:'bottom',labels:{padding:10,font:{size:10}}},tooltip:{callbacks:{label:ctx=>` ${fmt(ctx.raw)} (${pct(ctx.raw,tot)})`}}}}
  });

  // STATS
  document.getElementById('stats-'+pid).innerHTML=`<div style="display:flex;flex-direction:column;gap:9px;font-size:0.83rem;">
    <div style="display:flex;justify-content:space-between;"><span style="color:var(--text-muted)">Votos válidos</span><span style="font-weight:700;color:${c}">${fmt(t.validos)}</span></div>
    <div style="display:flex;justify-content:space-between;"><span style="color:var(--text-muted)">Votos nulos</span><span style="font-weight:700;color:#f74f6e">${fmt(t.nulos)}</span></div>
    <div style="display:flex;justify-content:space-between;"><span style="color:var(--text-muted)">Votos brancos</span><span style="font-weight:700;color:#8b93b8">${fmt(t.brancos)}</span></div>
    <div style="display:flex;justify-content:space-between;padding-top:8px;border-top:1px solid var(--border);"><span style="color:var(--text-muted)">Total</span><span style="font-weight:700">${fmt(tot)}</span></div>
    <div style="display:flex;justify-content:space-between;"><span style="color:var(--text-muted)">Candidatos</span><span style="font-weight:700">${d.ranking.length}</span></div>
  </div>`;

  // BAR
  destroyChart('bar-'+pid);
  _charts['bar-'+pid]=new Chart(document.getElementById('bar-'+pid).getContext('2d'),{
    type:'bar',
    data:{labels:top15.map(([n])=>tc(sh(n,20))),datasets:[{label:'Votos',data:top15.map(([,v])=>v),backgroundColor:top15.map((_,i)=>i===0?c:c+'70'),borderRadius:5,borderSkipped:false}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{callbacks:{label:ctx=>` ${fmt(ctx.raw)} votos (${pct(ctx.raw,tot)})`}}},scales:{y:{grid:{color:'#2e3352'},ticks:{callback:v=>v>=1000?(v/1000).toFixed(0)+'k':v}},x:{grid:{display:false},ticks:{maxRotation:38,font:{size:10}}}}}
  });

  // HEAT TABLE
  const top3names=d.ranking.slice(0,3).map(([n])=>n);
  const muniData=DATA.municipios.map(m=>{
    const vs=top3names.map(n=>(d.by_municipio[n]||{})[m]||0);
    const wi=vs.indexOf(Math.max(...vs));
    return{m,vs,wi,total:vs.reduce((a,b)=>a+b,0)};
  }).filter(x=>x.total>0).sort((a,b)=>b.total-a.total).slice(0,25);

  const colors=['#4f6ef7','#f7934f','#4fcf8c'];
  document.getElementById('heat-'+pid).innerHTML=`<div style="overflow-x:auto;">
    <table class="ht"><thead><tr>
      <th>Município</th>
      ${top3names.map((n,i)=>`<th style="color:${colors[i]}">${tc(sh(n,16))}</th>`).join('')}
      <th>Vencedor</th>
    </tr></thead><tbody>
    ${muniData.map(({m,vs,wi})=>`<tr>
      <td style="font-weight:500">${tc(m)}</td>
      ${vs.map((v,i)=>`<td class="${i===wi?'wa':''}">${fmt(v)}</td>`).join('')}
      <td style="font-size:0.76rem;font-weight:600;color:${colors[wi]}">${tc(sh(top3names[wi],18))}</td>
    </tr>`).join('')}
    </tbody></table></div>`;
}

// ─── TABS ───
document.getElementById('cargo-tabs').addEventListener('click',e=>{
  const btn=e.target.closest('.tab');
  if(!btn)return;
  const cargo=btn.dataset.cargo;
  document.querySelectorAll('.tab').forEach(t=>t.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('.tab-panel').forEach(p=>p.classList.remove('active'));
  document.getElementById('panel-'+cargo.replace(/ /g,'_')).classList.add('active');
});

// ─── COMPARE ───
let cmpChartMain=null,cmpChartZone=null;

function updateCmpCandidates(){
  const cargo=document.getElementById('cmp-cargo').value;
  const ranking=DATA.cargos[cargo].ranking;
  ['cmp-a','cmp-b'].forEach((id,idx)=>{
    const sel=document.getElementById(id);
    sel.innerHTML=ranking.map(([n],i)=>`<option value="${n}" ${i===idx?'selected':''}>${tc(n)}</option>`).join('');
  });
  runComparison();
}

function runComparison(){
  const cargo=document.getElementById('cmp-cargo').value;
  const cA=document.getElementById('cmp-a').value;
  const cB=document.getElementById('cmp-b').value;
  if(!cA||!cB)return;

  const d=DATA.cargos[cargo],t=DATA.totals[cargo];
  const tot=t.validos+t.brancos+t.nulos;
  const vA=d.ranking.find(([n])=>n===cA)?.[1]||0;
  const vB=d.ranking.find(([n])=>n===cB)?.[1]||0;
  const mA=d.by_municipio[cA]||{};
  const mB=d.by_municipio[cB]||{};
  const zA=d.by_zona[cA]||{};
  const zB=d.by_zona[cB]||{};

  const winsA=[],winsB=[];
  DATA.municipios.forEach(m=>{
    const va=mA[m]||0,vb=mB[m]||0;
    if(va>0||vb>0){if(va>vb)winsA.push({m,va,vb});else if(vb>va)winsB.push({m,va,vb});}
  });
  winsA.sort((a,b)=>(b.va-b.vb)-(a.va-a.vb));
  winsB.sort((a,b)=>(b.vb-b.va)-(a.vb-a.va));

  const el=document.getElementById('compare-results');
  el.innerHTML=`
    <div class="compare-header">
      <div class="cand-card" style="border-top:3px solid #4f6ef7">
        <div class="cand-name" style="color:#4f6ef7">${tc(cA)}</div>
        <div class="cand-votes" style="color:#4f6ef7">${fmt(vA)}</div>
        <div class="cand-pct">${pct(vA,tot)} dos votos</div>
        <div style="margin-top:8px;font-size:0.78rem;color:var(--text-muted)">Venceu em <strong style="color:#4f6ef7">${winsA.length}</strong> municípios</div>
      </div>
      <div class="vs">VS</div>
      <div class="cand-card" style="border-top:3px solid #f7934f">
        <div class="cand-name" style="color:#f7934f">${tc(cB)}</div>
        <div class="cand-votes" style="color:#f7934f">${fmt(vB)}</div>
        <div class="cand-pct">${pct(vB,tot)} dos votos</div>
        <div style="margin-top:8px;font-size:0.78rem;color:var(--text-muted)">Venceu em <strong style="color:#f7934f">${winsB.length}</strong> municípios</div>
      </div>
    </div>
    <div class="chart-card" style="margin-bottom:16px;">
      <h3>Votos por Município (Top 25 combinados)</h3>
      <div style="height:320px;"><canvas id="cmp-chart-main"></canvas></div>
    </div>
    <div class="wins-grid" style="margin-bottom:16px;">
      <div class="wins-col">
        <h4 style="color:#4f6ef7">🏆 Onde ${tc(sh(cA,18))} venceu (${winsA.length})</h4>
        <div class="scroll" style="max-height:220px;">
          ${winsA.slice(0,25).map(({m,va,vb})=>`<div class="wi a"><span>${tc(m)}</span><span style="color:var(--text-muted);font-size:0.76rem">${fmt(va)} vs ${fmt(vb)}</span></div>`).join('')}
        </div>
      </div>
      <div class="wins-col">
        <h4 style="color:#f7934f">🏆 Onde ${tc(sh(cB,18))} venceu (${winsB.length})</h4>
        <div class="scroll" style="max-height:220px;">
          ${winsB.slice(0,25).map(({m,va,vb})=>`<div class="wi b"><span>${tc(m)}</span><span style="color:var(--text-muted);font-size:0.76rem">${fmt(vb)} vs ${fmt(va)}</span></div>`).join('')}
        </div>
      </div>
    </div>
    <div class="chart-card">
      <h3>Votos por Zona Eleitoral</h3>
      <div style="height:260px;"><canvas id="cmp-chart-zone"></canvas></div>
    </div>
  `;

  // Main comparison chart
  const topMunis=DATA.municipios.map(m=>({m,tot:(mA[m]||0)+(mB[m]||0)})).filter(x=>x.tot>0).sort((a,b)=>b.tot-a.tot).slice(0,25);
  if(cmpChartMain)cmpChartMain.destroy();
  cmpChartMain=new Chart(document.getElementById('cmp-chart-main').getContext('2d'),{
    type:'bar',
    data:{labels:topMunis.map(({m})=>tc(sh(m,14))),datasets:[
      {label:tc(sh(cA,22)),data:topMunis.map(({m})=>mA[m]||0),backgroundColor:'#4f6ef7bb',borderRadius:4},
      {label:tc(sh(cB,22)),data:topMunis.map(({m})=>mB[m]||0),backgroundColor:'#f7934fbb',borderRadius:4}
    ]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top',labels:{font:{size:10}}},tooltip:{callbacks:{label:ctx=>` ${fmt(ctx.raw)} votos`}}},scales:{y:{grid:{color:'#2e3352'},ticks:{callback:v=>v>=1000?(v/1000).toFixed(0)+'k':v}},x:{grid:{display:false},ticks:{maxRotation:40,font:{size:9}}}}}
  });

  // Zone chart
  const allZ=[...new Set([...Object.keys(zA),...Object.keys(zB)])].sort((a,b)=>+a-+b);
  setTimeout(()=>{
    const zctx=document.getElementById('cmp-chart-zone');
    if(!zctx)return;
    if(cmpChartZone)cmpChartZone.destroy();
    cmpChartZone=new Chart(zctx.getContext('2d'),{
      type:'bar',
      data:{labels:allZ.map(z=>'Z.'+z),datasets:[
        {label:tc(sh(cA,20)),data:allZ.map(z=>zA[z]||0),backgroundColor:'#4f6ef7bb',borderRadius:3},
        {label:tc(sh(cB,20)),data:allZ.map(z=>zB[z]||0),backgroundColor:'#f7934fbb',borderRadius:3}
      ]},
      options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top',labels:{font:{size:10}}},tooltip:{callbacks:{label:ctx=>` ${fmt(ctx.raw)} votos`}}},scales:{y:{grid:{color:'#2e3352'},ticks:{callback:v=>v>=1000?(v/1000).toFixed(0)+'k':v}},x:{grid:{display:false},ticks:{maxRotation:45,font:{size:8}}}}}
    });
  },80);
}

// ─── MUNICIPAL ANALYSIS ───
const muniCharts={};
function initMuniSelect(){
  const sel=document.getElementById('muni-select');
  DATA.municipios.sort().forEach(m=>{const o=document.createElement('option');o.value=m;o.textContent=tc(m);sel.appendChild(o);});
}

function updateMuni(){
  const muni=document.getElementById('muni-select').value;
  const fc=document.getElementById('muni-cargo').value;
  const cont=document.getElementById('muni-results');
  if(!muni){cont.classList.add('hidden');document.getElementById('muni-pdf-area').classList.add('hidden');return;}
  cont.classList.remove('hidden');
  Object.values(muniCharts).forEach(c=>c.destroy());
  const cargos=fc==='all'?['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL']:[fc];
  cont.innerHTML=`<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:16px;">`+
    cargos.map(cargo=>`<div class="chart-card"><h3>${CARGO_ICONS[cargo]} ${cargo} em ${tc(muni)}</h3><div style="height:240px;"><canvas id="mc-${cargo.replace(/ /g,'_')}"></canvas></div></div>`).join('')+'</div>';
  cargos.forEach(cargo=>{
    const d=DATA.cargos[cargo];
    const c=CARGO_COLORS[cargo];
    const id='mc-'+cargo.replace(/ /g,'_');
    const items=d.ranking.map(([n])=>({n,v:(d.by_municipio[n]||{})[muni]||0})).filter(x=>x.v>0).sort((a,b)=>b.v-a.v).slice(0,10);
    const ctx=document.getElementById(id);
    if(!ctx)return;
    muniCharts[id]=new Chart(ctx.getContext('2d'),{type:'bar',data:{labels:items.map(x=>tc(sh(x.n,20))),datasets:[{label:'Votos',data:items.map(x=>x.v),backgroundColor:items.map((_,i)=>i===0?c:c+'65'),borderRadius:5}]},options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{callbacks:{label:ctx=>` ${fmt(ctx.raw)} votos`}}},scales:{x:{grid:{color:'#2e3352'},ticks:{callback:v=>v>=1000?(v/1000).toFixed(0)+'k':v}},y:{grid:{display:false},ticks:{font:{size:10}}}}}});
  });
  document.getElementById('muni-pdf-area').classList.remove('hidden');
}

// ─── MUNI STATS SECTION ───
function initMuniStatsSelect(){
  const sel=document.getElementById('mstats-select');
  DATA.municipios.sort().forEach(m=>{
    const o=document.createElement('option');o.value=m;o.textContent=tc(m);sel.appendChild(o);
  });
}

const _msCharts={};
function renderMuniStats(){
  const muni=document.getElementById('mstats-select').value;
  const ph=document.getElementById('mstats-placeholder');
  const res=document.getElementById('mstats-results');
  if(!muni){ph.classList.remove('hidden');res.classList.add('hidden');document.getElementById('mstats-pdf-area').classList.add('hidden');return;}
  ph.classList.add('hidden');
  res.classList.remove('hidden');
  Object.values(_msCharts).forEach(c=>c.destroy());

  const CARGOS=['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL'];
  const MEDALS=['🥇','🥈','🥉','4️⃣','5️⃣'];

  res.innerHTML=`<div class="ms-cargos-grid">`+CARGOS.map(cargo=>{
    const d=DATA.cargos[cargo];
    const color=CARGO_COLORS[cargo];
    const cid='ms-'+cargo.replace(/ /g,'_');

    // Build ranked list for this muni
    const ranked=d.ranking
      .map(([n])=>({n,v:(d.by_municipio[n]||{})[muni]||0}))
      .filter(x=>x.v>0)
      .sort((a,b)=>b.v-a.v);

    const totalMuni=ranked.reduce((s,x)=>s+x.v,0);
    const top5=ranked.slice(0,5);
    const least=ranked[ranked.length-1];
    const maxV=top5[0]?.v||1;

    // Stat cards: 1st, 2nd, least voted
    const s1=ranked[0],s2=ranked[1];

    return `<div class="ms-cargo-panel">
      <div class="ms-cargo-title" style="color:${color}">${CARGO_ICONS[cargo]} ${cargo}</div>

      <div class="ms-stat-cards">
        <div class="ms-stat" style="border-top:2px solid var(--gold)">
          <div class="ms-label">🥇 Mais Votado</div>
          <div class="ms-val" style="color:var(--gold)">${s1?fmt(s1.v):'—'}</div>
          <div class="ms-name">${s1?tc(sh(s1.n,22)):'—'}</div>
        </div>
        <div class="ms-stat" style="border-top:2px solid var(--silver)">
          <div class="ms-label">🥈 2º Lugar</div>
          <div class="ms-val" style="color:var(--silver)">${s2?fmt(s2.v):'—'}</div>
          <div class="ms-name">${s2?tc(sh(s2.n,22)):'—'}</div>
        </div>
        <div class="ms-stat" style="border-top:2px solid ${color}">
          <div class="ms-label">📋 Total Votos</div>
          <div class="ms-val" style="color:${color}">${fmt(totalMuni)}</div>
          <div class="ms-name">${ranked.length} candidatos com votos</div>
        </div>
      </div>

      <div style="font-size:0.76rem;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-bottom:8px;">Top 5 Candidatos</div>
      <ul class="ms-top5">
        ${top5.map(({n,v},i)=>`<li class="ms-item">
          <span class="ms-medal">${MEDALS[i]}</span>
          <span class="ms-iname">${tc(n)}</span>
          <div class="ms-ibar-wrap"><div class="ms-ibar" style="width:${(v/maxV*100).toFixed(1)}%;background:${i===0?color:color+'70'}"></div></div>
          <span class="ms-ivotes">${fmt(v)}</span>
          <span class="ms-ipct">${pct(v,totalMuni)}</span>
        </li>`).join('')}
      </ul>

      <div style="height:170px;margin-bottom:12px;"><canvas id="${cid}"></canvas></div>

      ${least&&least!==s1?`<div class="ms-last">
        <div><div class="ms-last-label">📉 Menos Votado</div><div style="font-weight:500;margin-top:2px;">${tc(sh(least.n,28))}</div></div>
        <div style="text-align:right;"><div style="font-size:1rem;font-weight:800;color:#f74f6e">${fmt(least.v)}</div><div style="font-size:0.72rem;color:var(--text-muted)">${pct(least.v,totalMuni)}</div></div>
      </div>`:''}
    </div>`;
  }).join('')+'</div>';

  // Render charts after DOM update
  setTimeout(()=>{
    CARGOS.forEach(cargo=>{
      const d=DATA.cargos[cargo];
      const color=CARGO_COLORS[cargo];
      const cid='ms-'+cargo.replace(/ /g,'_');
      const ctx=document.getElementById(cid);
      if(!ctx)return;

      const ranked=d.ranking
        .map(([n])=>({n,v:(d.by_municipio[n]||{})[muni]||0}))
        .filter(x=>x.v>0)
        .sort((a,b)=>b.v-a.v)
        .slice(0,5);

      _msCharts[cid]=new Chart(ctx.getContext('2d'),{
        type:'bar',
        data:{
          labels:ranked.map(x=>tc(sh(x.n,18))),
          datasets:[{
            label:'Votos',
            data:ranked.map(x=>x.v),
            backgroundColor:ranked.map((_,i)=>i===0?color:color+'65'),
            borderRadius:6,
            borderSkipped:false,
          }]
        },
        options:{
          indexAxis:'y',
          responsive:true,maintainAspectRatio:false,
          plugins:{legend:{display:false},tooltip:{callbacks:{label:ctx=>` ${fmt(ctx.raw)} votos`}}},
          scales:{
            x:{grid:{color:'#2e3352'},ticks:{callback:v=>v>=1000?(v/1000).toFixed(1)+'k':v,font:{size:9}}},
            y:{grid:{display:false},ticks:{font:{size:10}}}
          }
        }
      });
    });
  },50);
  document.getElementById('mstats-pdf-area').classList.remove('hidden');
}

// ─── ZONE ANALYSIS ───
let zoneChart=null;
function updateZoneCands(){
  const cargo=document.getElementById('zone-cargo').value;
  const sel=document.getElementById('zone-cand');
  sel.innerHTML=DATA.cargos[cargo].ranking.slice(0,30).map(([n])=>`<option value="${n}">${tc(n)}</option>`).join('');
  renderZoneChart();
}
function renderZoneChart(){
  const cargo=document.getElementById('zone-cargo').value;
  const cand=document.getElementById('zone-cand').value;
  if(!cand)return;
  const zd=DATA.cargos[cargo].by_zona[cand]||{};
  const c=CARGO_COLORS[cargo];
  const zonas=Object.keys(zd).sort((a,b)=>+a-+b);
  if(zoneChart)zoneChart.destroy();
  zoneChart=new Chart(document.getElementById('zone-chart').getContext('2d'),{
    type:'bar',
    data:{labels:zonas.map(z=>'Zona '+z),datasets:[{label:'Votos',data:zonas.map(z=>zd[z]),backgroundColor:c+'bb',borderColor:c,borderWidth:1,borderRadius:5}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{callbacks:{label:ctx=>` ${fmt(ctx.raw)} votos`}}},scales:{y:{grid:{color:'#2e3352'},ticks:{callback:v=>v>=1000?(v/1000).toFixed(0)+'k':v}},x:{grid:{display:false},ticks:{maxRotation:45,font:{size:9}}}}}
  });
}

// ─── INSIGHTS ───
function buildInsights(){
  const el=document.getElementById('insights');
  const gov=DATA.cargos['GOVERNADOR'];
  const sen=DATA.cargos['SENADOR'];
  const dep=DATA.cargos['DEPUTADO ESTADUAL'];
  const totGov=DATA.totals['GOVERNADOR'];
  const totGovTotal=totGov.validos+totGov.brancos+totGov.nulos;

  const govW=gov.ranking[0];
  const bestMuni=Object.entries(gov.by_municipio[govW[0]]||{}).sort((a,b)=>b[1]-a[1])[0];
  const senMargin=sen.ranking[0][1]-sen.ranking[1][1];

  // Find most contested municipality (smallest diff % for GOV)
  const contested=DATA.municipios.map(m=>{
    const va=(gov.by_municipio[gov.ranking[0][0]]||{})[m]||0;
    const vb=(gov.by_municipio[gov.ranking[1][0]]||{})[m]||0;
    const s=va+vb;
    return{m,diff:s>200?Math.abs(va-vb)/s:1};
  }).sort((a,b)=>a.diff-b.diff)[0];

  // Zone with highest votes for governor winner
  const bestZone=Object.entries(gov.by_zona[govW[0]]||{}).sort((a,b)=>b[1]-a[1])[0];

  const ins=[
    {icon:'🏆',color:'#4f6ef7',title:'Maior Votação Municipal (Gov.)',text:`<strong>${tc(govW[0])}</strong> teve sua maior votação em <strong>${bestMuni?tc(bestMuni[0]):'—'}</strong> com ${bestMuni?fmt(bestMuni[1]):'—'} votos.`},
    {icon:'📊',color:'#4fcf8c',title:'Disputa pelo Senado',text:`<strong>${tc(sen.ranking[0][0])}</strong> venceu por <strong>${fmt(senMargin)}</strong> votos. Foram ${fmt(sen.ranking[0][1])} × ${fmt(sen.ranking[1][1])}.`},
    {icon:'⚔️',color:'#fbbf24',title:'Município mais Disputado (Gov.)',text:`<strong>${contested?tc(contested.m):'—'}</strong> foi onde a disputa pelo Governo foi mais acirrada, com menor margem percentual entre 1º e 2º.`},
    {icon:'🗺️',color:'#f7934f',title:'Zona com Maior Votação (Gov.)',text:`A <strong>Zona ${bestZone?bestZone[0]:'—'}</strong> concentrou ${bestZone?fmt(bestZone[1]):'—'} votos para o governador eleito.`},
    {icon:'👥',color:'#f74f6e',title:'Campo de Candidatos',text:`Foram <strong>${dep.ranking.length}</strong> candidatos a Dep. Estadual. O mais votado obteve ${fmt(dep.ranking[0][1])} votos, ${(dep.ranking[0][1]/dep.ranking[dep.ranking.length-1][1]).toFixed(0)}x mais que o último.`},
    {icon:'🎯',color:'#a855f7',title:'Concentração de Votos',text:`Os 3 mais votados para Dep. Federal concentraram ${pct(DATA.cargos['DEPUTADO FEDERAL'].ranking.slice(0,3).reduce((s,[,v])=>s+v,0),DATA.totals['DEPUTADO FEDERAL'].validos)} dos votos válidos.`},
  ];
  el.innerHTML=ins.map(({icon,color,title,text})=>`
    <div class="card" style="cursor:default;">
      <div class="card-bar" style="background:${color}"></div>
      <div style="font-size:1.4rem;margin-bottom:8px;">${icon}</div>
      <div style="font-size:0.78rem;font-weight:700;color:${color};margin-bottom:6px;text-transform:uppercase;letter-spacing:0.5px;">${title}</div>
      <div style="font-size:0.85rem;line-height:1.6;color:var(--text-muted);">${text}</div>
    </div>`).join('');
}

""")  # close JS string before GeoJSON injection
html_parts.append('const PIMAP_GEO=')
html_parts.append(PIMAP_GEOJSON)
html_parts.append(';\n')
html_parts.append(NEW_MAP_JS)
html_parts.append("""
// ─── INSIGHTS POR CANDIDATO ───
function updateIcCandidates(){
  const cargo=document.getElementById('ic-cargo').value;
  const sel=document.getElementById('ic-candidate');
  sel.innerHTML=DATA.cargos[cargo].ranking.map(([n])=>`<option value="${n}">${tc(n)}</option>`).join('');
  renderCandidateInsights();
}

let _icChart1=null,_icChart2=null;

function renderCandidateInsights(){
  const cargo=document.getElementById('ic-cargo').value;
  const cand=document.getElementById('ic-candidate').value;
  if(!cand)return;

  document.getElementById('ic-placeholder').classList.add('hidden');
  const res=document.getElementById('ic-results');
  res.classList.remove('hidden');
  if(_icChart1){_icChart1.destroy();_icChart1=null;}
  if(_icChart2){_icChart2.destroy();_icChart2=null;}

  const d=DATA.cargos[cargo];
  const t=DATA.totals[cargo];
  const color=CARGO_COLORS[cargo];
  const totalValid=t.validos;
  const totalAll=t.validos+t.brancos+t.nulos;
  const myTotalVotes=d.ranking.find(([n])=>n===cand)?.[1]||0;
  const myRankGlobal=d.ranking.findIndex(([n])=>n===cand)+1;
  const totalCandidates=d.ranking.length;
  const muniVotes=d.by_municipio[cand]||{};
  const zonaVotes=d.by_zona[cand]||{};

  // ── PER-MUNICIPALITY FULL ANALYSIS ──
  const muniAnalysis=DATA.municipios.map(muni=>{
    const myV=(muniVotes[muni]||0);
    const allRanked=d.ranking
      .map(([n])=>({n,v:(d.by_municipio[n]||{})[muni]||0}))
      .filter(x=>x.v>0)
      .sort((a,b)=>b.v-a.v);
    const totalMuni=allRanked.reduce((s,x)=>s+x.v,0);
    if(totalMuni===0)return null;
    const myPos=allRanked.findIndex(x=>x.n===cand)+1;
    const leader=allRanked[0];
    const rivals=allRanked.filter(x=>x.n!==cand).slice(0,3);
    const mainRival=rivals[0];
    const deficit=myPos>1?(leader.v-myV):0;
    const deficitPct=totalMuni>0?deficit/totalMuni:0;
    const myShare=totalMuni>0?myV/totalMuni:0;
    const isWinner=myPos===1;
    const margin=isWinner&&allRanked[1]?myV-allRanked[1].v:0;
    const marginPct=totalMuni>0?margin/totalMuni:0;
    return{muni,myV,myPos,totalMuni,leader,rivals,mainRival,deficit,deficitPct,myShare,isWinner,margin,marginPct,allRanked};
  }).filter(Boolean);

  const muniWithVotes=muniAnalysis.filter(x=>x.myV>0);
  const muniWon=muniAnalysis.filter(x=>x.isWinner);
  const muniLost=muniAnalysis.filter(x=>!x.isWinner&&x.myV>0);

  // ── ZONE ANALYSIS ──
  const zonaAnalysis=Object.entries(zonaVotes).map(([zona,myV])=>{
    const allInZona=d.ranking.map(([n])=>({n,v:(d.by_zona[n]||{})[zona]||0})).filter(x=>x.v>0).sort((a,b)=>b.v-a.v);
    const totalZona=allInZona.reduce((s,x)=>s+x.v,0);
    const myPos=allInZona.findIndex(x=>x.n===cand)+1;
    const leader=allInZona[0];
    return{zona,myV,myPos,totalZona,leader,myShare:totalZona>0?myV/totalZona:0};
  }).sort((a,b)=>b.myV-a.myV);

  // ── SCORING ──
  // Opportunity: muni where cand is 2nd and deficit <= 25% of totalMuni
  const opportunities=muniLost
    .filter(x=>x.myPos<=3&&x.deficitPct<=0.30&&x.totalMuni>=50)
    .sort((a,b)=>a.deficitPct-b.deficitPct)
    .slice(0,10);

  // Strongholds: won with margin > 10%
  const strongholds=muniWon
    .filter(x=>x.marginPct>=0.10&&x.myV>=10)
    .sort((a,b)=>b.margin-a.margin)
    .slice(0,10);

  // Weak zones: muni with votes but very low share (<5%) or absent
  const weakZones=muniAnalysis
    .filter(x=>x.myV>0&&x.myShare<0.05&&x.totalMuni>=100)
    .sort((a,b)=>b.totalMuni-a.totalMuni)
    .slice(0,8);

  // Untapped: muni where cand has 0 votes but has potential (large electorate)
  const untapped=muniAnalysis
    .filter(x=>x.myV===0&&x.totalMuni>=200)
    .sort((a,b)=>b.totalMuni-a.totalMuni)
    .slice(0,8);

  // Main rivals: aggregated by candidate across all municipios
  const rivalMap={};
  muniLost.forEach(({rivals})=>{
    rivals.forEach(({n,v},i)=>{
      if(!rivalMap[n])rivalMap[n]={name:n,munis:0,totalVotes:0,victories:0};
      rivalMap[n].munis++;
      rivalMap[n].totalVotes+=v;
      if(i===0)rivalMap[n].victories++;
    });
  });
  const topRivals=Object.values(rivalMap).sort((a,b)=>b.victories-a.victories).slice(0,6);

  // Per-muni main rivals (where cand lost to specific rival)
  const rivalsByMuni=muniLost
    .filter(x=>x.mainRival&&x.myPos===2)
    .sort((a,b)=>b.totalMuni-a.totalMuni)
    .slice(0,8);

  // ── METRICS ──
  const presenceRate=((muniWithVotes.length/DATA.municipios.length)*100).toFixed(0);
  const winRate=((muniWon.length/(muniWithVotes.length||1))*100).toFixed(0);
  const avgShare=(muniWithVotes.reduce((s,x)=>s+x.myShare,0)/(muniWithVotes.length||1)*100).toFixed(1);
  const concentrationTop5=muniWithVotes.sort((a,b)=>b.myV-a.myV).slice(0,5).reduce((s,x)=>s+x.myV,0);
  const concentrationPct=myTotalVotes>0?((concentrationTop5/myTotalVotes)*100).toFixed(0):0;

  // ── CAMPAIGN SCORE ──
  // 0-100 score for each opportunity muni
  function oppScore(x){
    const posFactor=(x.myPos===2?1:x.myPos===3?0.7:0.5);
    const deficitFactor=1-x.deficitPct;
    const sizeFactor=Math.min(x.totalMuni/5000,1);
    return(posFactor*0.4+deficitFactor*0.4+sizeFactor*0.2)*100;
  }

  // ── NARRATIVE SUMMARY ──
  const posDesc=myRankGlobal===1?'o candidato mais votado':myRankGlobal<=3?`${myRankGlobal}º mais votado`:`${myRankGlobal}º colocado`;
  const strengthDesc=muniWon.length===0?'não venceu em nenhum município':muniWon.length===1?'venceu em 1 município':`venceu em ${muniWon.length} municípios`;
  const topMuni=muniWithVotes.sort((a,b)=>b.myV-a.myV)[0];
  const topRival=topRivals[0];

  // ── RENDER ──
  res.innerHTML=`
  <div class="ic-hero" style="border-left-color:${color}">
    <div class="ic-hero-rank" style="color:${color}">#${myRankGlobal}</div>
    <div>
      <div class="ic-hero-name">${tc(cand)}</div>
      <div class="ic-hero-cargo">${CARGO_ICONS[cargo]} ${cargo} &middot; Piauí 2022</div>
      <div style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap;">
        ${myRankGlobal===1?'<span class="ic-tag tag-green">Eleito 🏆</span>':''}
        ${muniWon.length>0?`<span class="ic-tag tag-blue">Venceu ${muniWon.length} municípios</span>`:''}
        ${opportunities.length>0?`<span class="ic-tag tag-yellow">${opportunities.length} oportunidades</span>`:''}
        ${parseFloat(avgShare)>20?'<span class="ic-tag tag-green">Forte penetração</span>':parseFloat(avgShare)<5?'<span class="ic-tag tag-red">Baixa penetração</span>':''}
      </div>
    </div>
    <div class="ic-hero-stats">
      <div class="ic-hero-votes" style="color:${color}">${fmt(myTotalVotes)}</div>
      <div class="ic-hero-pct">votos totais</div>
      <div style="font-size:0.8rem;color:var(--text-muted);margin-top:4px;">${pct(myTotalVotes,totalAll)} do total apurado</div>
      <div style="font-size:0.8rem;color:var(--text-muted);">${pct(myTotalVotes,totalValid)} dos votos válidos</div>
    </div>
  </div>

  <div class="ic-metrics-row">
    <div class="ic-metric">
      <div class="ic-m-val" style="color:${color}">${presenceRate}%</div>
      <div class="ic-m-lbl">Presença nos Municípios</div>
      <div class="score-bar"><div class="score-fill" style="width:${presenceRate}%;background:${color}"></div></div>
    </div>
    <div class="ic-metric">
      <div class="ic-m-val" style="color:#4fcf8c">${winRate}%</div>
      <div class="ic-m-lbl">Taxa de Vitória Municipal</div>
      <div class="score-bar"><div class="score-fill" style="width:${winRate}%;background:#4fcf8c"></div></div>
    </div>
    <div class="ic-metric">
      <div class="ic-m-val" style="color:#fbbf24">${avgShare}%</div>
      <div class="ic-m-lbl">Média de Votos/Município</div>
      <div class="score-bar"><div class="score-fill" style="width:${Math.min(avgShare,100)}%;background:#fbbf24"></div></div>
    </div>
    <div class="ic-metric">
      <div class="ic-m-val" style="color:#f7934f">${concentrationPct}%</div>
      <div class="ic-m-lbl">Concentração Top 5 Munic.</div>
      <div class="score-bar"><div class="score-fill" style="width:${concentrationPct}%;background:#f7934f"></div></div>
    </div>
  </div>

  <div class="ic-summary-block">
    <div class="ic-summary-title">🧠 Análise Geral do Candidato</div>
    <div class="ic-summary-text">
      <strong>${tc(cand)}</strong> foi ${posDesc} no cargo de ${cargo.toLowerCase()}, com <strong>${fmt(myTotalVotes)}</strong> votos
      (${pct(myTotalVotes,totalValid)} dos votos válidos), entre <strong>${totalCandidates}</strong> candidatos.
      O candidato ${strengthDesc}, e estava presente em <strong>${muniWithVotes.length}</strong> dos ${DATA.municipios.length} municípios do Piauí.
      ${topMuni?`Seu melhor desempenho foi em <strong>${tc(topMuni.muni)}</strong> com <strong>${fmt(topMuni.myV)}</strong> votos (${(topMuni.myShare*100).toFixed(1)}% do município).`:''}
      ${topRival?`Seu maior rival foi <strong>${tc(topRival.name)}</strong>, que o superou em <strong>${topRival.victories}</strong> municípios.`:''}
      ${opportunities.length>0?`Há <strong>${opportunities.length}</strong> municípios com alto potencial de recuperação de votos para uma próxima eleição.`:''}
      ${concentrationPct>60?'⚠️ Alta concentração geográfica: os votos estão muito centralizados em poucos municípios, o que representa risco eleitoral.'
        :concentrationPct<30?'✅ Boa distribuição geográfica: votos bem espalhados pelo estado.'
        :'A distribuição geográfica dos votos é moderada.'}
    </div>
  </div>

  <div class="ic-grid">
    <div class="ic-panel">
      <div class="ic-panel-title" style="color:#4fcf8c">✅ Fortalezas — Municípios Dominados</div>
      ${strongholds.length===0?'<div style="color:var(--text-muted);font-size:0.82rem;padding:8px 0">Nenhum município com vitória expressiva encontrado.</div>':
      strongholds.slice(0,8).map(({muni,myV,margin,marginPct,totalMuni},i)=>`
        <div class="ic-item">
          <span class="ic-item-num">${i+1}</span>
          <span class="ic-item-name">${tc(muni)}<span class="ic-tag tag-green">+${(marginPct*100).toFixed(0)}%</span></span>
          <div class="ic-item-bar-wrap"><div class="ic-item-bar" style="width:${(myV/strongholds[0].myV*100).toFixed(0)}%;background:#4fcf8c"></div></div>
          <span class="ic-item-val">${fmt(myV)}</span>
          <span class="ic-item-sub">+${fmt(margin)}</span>
        </div>`).join('')}
    </div>

    <div class="ic-panel">
      <div class="ic-panel-title" style="color:#fbbf24">🎯 Oportunidades — Onde Pode Virar</div>
      ${opportunities.length===0?'<div style="color:var(--text-muted);font-size:0.82rem;padding:8px 0">Nenhuma oportunidade de virada identificada.</div>':
      opportunities.map(({muni,myV,deficit,deficitPct,myPos,totalMuni},i)=>`
        <div class="ic-item">
          <span class="ic-item-num">${i+1}</span>
          <span class="ic-item-name">${tc(muni)}<span class="ic-tag tag-yellow">${myPos}º · -${(deficitPct*100).toFixed(0)}%</span></span>
          <div class="ic-item-bar-wrap"><div class="ic-item-bar" style="width:${Math.max(100-(deficitPct*200),10).toFixed(0)}%;background:#fbbf24"></div></div>
          <span class="ic-item-val">${fmt(myV)}</span>
          <span class="ic-item-sub">-${fmt(deficit)}</span>
        </div>`).join('')}
    </div>

    <div class="ic-panel">
      <div class="ic-panel-title" style="color:#f74f6e">📉 Pontos Fracos — Baixa Penetração</div>
      ${weakZones.length===0&&untapped.length===0?'<div style="color:var(--text-muted);font-size:0.82rem;padding:8px 0">Nenhuma zona crítica identificada.</div>':''}
      ${weakZones.slice(0,5).map(({muni,myV,myShare,totalMuni})=>`
        <div class="ic-item">
          <span class="ic-item-num">⚠️</span>
          <span class="ic-item-name">${tc(muni)}<span class="ic-tag tag-red">${(myShare*100).toFixed(1)}%</span></span>
          <div class="ic-item-bar-wrap"><div class="ic-item-bar" style="width:${(myShare*500).toFixed(0)}%;background:#f74f6e"></div></div>
          <span class="ic-item-val">${fmt(myV)}</span>
          <span class="ic-item-sub">${fmt(totalMuni)} tot</span>
        </div>`).join('')}
      ${untapped.slice(0,3).map(({muni,totalMuni})=>`
        <div class="ic-item">
          <span class="ic-item-num">❌</span>
          <span class="ic-item-name">${tc(muni)}<span class="ic-tag tag-red">Sem votos</span></span>
          <div class="ic-item-bar-wrap"><div class="ic-item-bar" style="width:0%;background:#f74f6e"></div></div>
          <span class="ic-item-val">0</span>
          <span class="ic-item-sub">${fmt(totalMuni)} tot</span>
        </div>`).join('')}
    </div>

    <div class="ic-panel">
      <div class="ic-panel-title" style="color:#f7934f">⚔️ Maiores Rivais (geral)</div>
      ${topRivals.length===0?'<div style="color:var(--text-muted);font-size:0.82rem;padding:8px 0">Sem dados de rivalidade suficientes.</div>':
      topRivals.map(({name,victories,munis,totalVotes},i)=>`
        <div class="ic-item">
          <span class="ic-item-num">${i+1}</span>
          <span class="ic-item-name">${tc(sh(name,22))}<span class="ic-tag tag-orange">${victories} vitórias</span></span>
          <div class="ic-item-bar-wrap"><div class="ic-item-bar" style="width:${(victories/(topRivals[0].victories||1)*100).toFixed(0)}%;background:#f7934f"></div></div>
          <span class="ic-item-val">${fmt(totalVotes)}</span>
          <span class="ic-item-sub">${munis} mun.</span>
        </div>`).join('')}
    </div>
  </div>

  <div class="ic-grid" style="grid-template-columns:1fr 1fr;margin-bottom:20px;">
    <div class="ic-panel">
      <div class="ic-panel-title" style="color:#f7934f">🗺️ Rivalidade por Município (onde perdeu de perto)</div>
      ${rivalsByMuni.length===0?'<div style="color:var(--text-muted);font-size:0.82rem;padding:8px 0">Sem dados.</div>':
      rivalsByMuni.map(({muni,myV,deficit,deficitPct,mainRival})=>`
        <div class="ic-rival-item">
          <div class="ic-rival-icon">⚔️</div>
          <div style="flex:1">
            <div class="ic-rival-muni">${tc(muni)} <span class="ic-tag tag-yellow">-${(deficitPct*100).toFixed(0)}%</span></div>
            <div class="ic-rival-name">Rival: ${tc(sh(mainRival.n,28))}</div>
            <div class="ic-rival-diff">${fmt(myV)} vs ${fmt(mainRival.v)} &middot; déficit de ${fmt(deficit)} votos</div>
          </div>
        </div>`).join('')}
    </div>

    <div class="ic-panel">
      <div class="ic-panel-title" style="color:#4f6ef7">🗺️ Desempenho por Zona Eleitoral</div>
      <div style="height:220px;"><canvas id="ic-zone-chart"></canvas></div>
      <div style="margin-top:12px;">
        ${zonaAnalysis.slice(0,4).map(({zona,myV,myPos,myShare})=>`
          <div style="display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid rgba(46,51,82,0.4);font-size:0.8rem;">
            <span style="color:var(--text-muted)">Zona ${zona}</span>
            <span style="font-weight:700">${fmt(myV)}</span>
            <span class="ic-tag ${myPos===1?'tag-green':myPos<=3?'tag-yellow':'tag-red'}">${myPos}º · ${(myShare*100).toFixed(1)}%</span>
          </div>`).join('')}
      </div>
    </div>
  </div>

  <div class="ic-panel" style="margin-bottom:0;">
    <div class="ic-panel-title" style="color:#4fcf8c">📣 Recomendações Estratégicas de Campanha</div>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px;margin-top:4px;">
      ${opportunities.slice(0,3).map(x=>{
        const score=oppScore(x).toFixed(0);
        return`<div class="ic-recom-item recom-hot">
          <div style="font-size:1.4rem">🔥</div>
          <div class="ic-recom-body">
            <div class="ic-recom-muni">${tc(x.muni)}</div>
            <div class="ic-recom-text">
              Atualmente em <strong>${x.myPos}º lugar</strong> com ${fmt(x.myV)} votos.
              O líder ${tc(sh(x.leader.n,20))} tem apenas <strong>${fmt(x.deficit)} votos a mais</strong> (${(x.deficitPct*100).toFixed(1)}% do total).
              ${x.mainRival?`Foque em combater <strong>${tc(sh(x.mainRival.n,18))}</strong> que é o principal rival aqui.`:''}
              Potencial real de virar o resultado com investimento focado.
            </div>
            <div class="ic-recom-badge" style="color:#4fcf8c">🎯 Alta Prioridade · Score ${score}/100</div>
          </div>
        </div>`;}).join('')}
      ${opportunities.slice(3,6).map(x=>{
        const score=oppScore(x).toFixed(0);
        return`<div class="ic-recom-item recom-med">
          <div style="font-size:1.4rem">⚡</div>
          <div class="ic-recom-body">
            <div class="ic-recom-muni">${tc(x.muni)}</div>
            <div class="ic-recom-text">
              Em <strong>${x.myPos}º lugar</strong> com ${fmt(x.myV)} votos. Déficit de <strong>${fmt(x.deficit)} votos</strong> para o 1º.
              ${x.mainRival?`Rivalidade com <strong>${tc(sh(x.mainRival.n,18))}</strong> pode ser superada com ações locais.`:'' }
            </div>
            <div class="ic-recom-badge" style="color:#fbbf24">⚡ Média Prioridade · Score ${score}/100</div>
          </div>
        </div>`;}).join('')}
      ${weakZones.slice(0,2).map(x=>`
        <div class="ic-recom-item recom-low">
          <div style="font-size:1.4rem">📢</div>
          <div class="ic-recom-body">
            <div class="ic-recom-muni">${tc(x.muni)}</div>
            <div class="ic-recom-text">
              Presença muito fraca com apenas ${fmt(x.myV)} votos (${(x.myShare*100).toFixed(1)}% do eleitorado local de ${fmt(x.totalMuni)}).
              Município com bom volume de votos disponíveis. Vale investir em visibilidade de marca.
            </div>
            <div class="ic-recom-badge" style="color:#f7934f">📢 Expansão de Território</div>
          </div>
        </div>`).join('')}
      ${untapped.slice(0,2).map(x=>`
        <div class="ic-recom-item recom-low">
          <div style="font-size:1.4rem">🌱</div>
          <div class="ic-recom-body">
            <div class="ic-recom-muni">${tc(x.muni)}</div>
            <div class="ic-recom-text">
              Candidato <strong>sem nenhum voto</strong> neste município, que teve ${fmt(x.totalMuni)} votos no total.
              Território completamente inexplorado — alto risco, alto potencial de retorno com presença de campanha.
            </div>
            <div class="ic-recom-badge" style="color:#f7934f">🌱 Território Inexplorado</div>
          </div>
        </div>`).join('')}
    </div>
  </div>`;

  // Zone chart
  setTimeout(()=>{
    const zctx=document.getElementById('ic-zone-chart');
    if(!zctx)return;
    const top10Zones=zonaAnalysis.slice(0,10);
    _icChart1=new Chart(zctx.getContext('2d'),{
      type:'bar',
      data:{
        labels:top10Zones.map(x=>'Z.'+x.zona),
        datasets:[{
          label:'Votos',
          data:top10Zones.map(x=>x.myV),
          backgroundColor:top10Zones.map(x=>x.myPos===1?color:color+'70'),
          borderRadius:4,
        }]
      },
      options:{
        responsive:true,maintainAspectRatio:false,
        plugins:{legend:{display:false},tooltip:{callbacks:{label:ctx=>{const z=top10Zones[ctx.dataIndex];return[` ${fmt(ctx.raw)} votos`,` ${z.myPos}º lugar · ${(z.myShare*100).toFixed(1)}%`];}}}},
        scales:{y:{grid:{color:'#2e3352'},ticks:{callback:v=>v>=1000?(v/1000).toFixed(0)+'k':v,font:{size:9}}},x:{grid:{display:false},ticks:{font:{size:9}}}}
      }
    });
  },60);
  document.getElementById('ic-pdf-area').classList.remove('hidden');
}

// ─── CANDIDATOS ELEITOS ───
const CARGO_LABEL={'GOVERNADOR':'Governador','SENADOR':'Senador','DEPUTADO FEDERAL':'Dep. Federal','DEPUTADO ESTADUAL':'Dep. Estadual'};
const CARGO_SEATS={'GOVERNADOR':1,'SENADOR':1,'DEPUTADO FEDERAL':10,'DEPUTADO ESTADUAL':30};
let _electedBarChart=null,_electedDonutChart=null;

function buildElectedSection(){
  _buildElectedSummaryCards();
  _buildElectedCharts();
  _buildElectedMatrix();
  _buildElectedPanels();
}

function _electedPartyInfo(code){
  return PARTY.parties[code]||{nome:'Partido '+code,sigla:'P'+code,cor:'#4b5563'};
}

function _buildElectedSummaryCards(){
  const cargos=['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL'];
  const icons={GOVERNADOR:'👑',SENADOR:'🏛️','DEPUTADO FEDERAL':'🇧🇷','DEPUTADO ESTADUAL':'📋'};
  const colors=['#4f6ef7','#4fcf8c','#f7934f','#f74f6e'];
  const el=document.getElementById('elected-summary-cards');
  el.innerHTML=cargos.map((cargo,i)=>{
    const ed=ELECTED[cargo];
    if(!ed)return '';
    const nParties=Object.keys(ed.by_party).length;
    const topEntry=Object.entries(ed.by_party).sort((a,b)=>b[1]-a[1])[0];
    const topParty=topEntry?_electedPartyInfo(topEntry[0]):null;
    const c=colors[i];
    return `<div class="elected-summary-card" style="background:${c}12;border-color:${c}30;">
      <div style="position:absolute;top:0;left:0;right:0;height:3px;background:${c}"></div>
      <div style="font-size:0.68rem;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:${c};margin-bottom:8px">${icons[cargo]} ${CARGO_LABEL[cargo]}</div>
      <div style="font-size:2rem;font-weight:900;color:#fff;line-height:1;margin-bottom:6px">${ed.seats}</div>
      <div style="font-size:0.72rem;color:var(--text-muted);margin-bottom:10px">vaga${ed.seats>1?'s':''} &middot; ${nParties} partido${nParties>1?'s':''}</div>
      ${topParty?`<div style="display:flex;align-items:center;gap:8px;background:rgba(255,255,255,0.05);border-radius:8px;padding:8px 10px;">
        <div style="width:30px;height:30px;border-radius:7px;background:${topParty.cor};display:flex;align-items:center;justify-content:center;font-size:0.7rem;font-weight:800;color:#fff;flex-shrink:0">${topParty.sigla}</div>
        <div>
          <div style="font-size:0.78rem;font-weight:600;color:#fff">${topParty.sigla} — ${topEntry[1]} cadeira${topEntry[1]>1?'s':''}</div>
          <div style="font-size:0.68rem;color:var(--text-muted)">${ed.method==='majority'?'por maioria':'por quociente'}</div>
        </div>
      </div>`:''}
    </div>`;
  }).join('');
}

function _buildElectedCharts(){
  // Aggregate seats per party across all cargos
  const partyTotal={};
  ['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL'].forEach(cargo=>{
    const ed=ELECTED[cargo];
    if(!ed)return;
    Object.entries(ed.by_party).forEach(([pc,seats])=>{
      partyTotal[pc]=(partyTotal[pc]||0)+seats;
    });
  });
  const sorted=Object.entries(partyTotal).sort((a,b)=>b[1]-a[1]);
  const labels=sorted.map(([pc])=>_electedPartyInfo(pc).sigla);
  const values=sorted.map(([,s])=>s);
  const colors=sorted.map(([pc])=>_electedPartyInfo(pc).cor);
  const total=values.reduce((s,v)=>s+v,0);

  if(_electedBarChart){_electedBarChart.destroy();_electedBarChart=null;}
  const bCtx=document.getElementById('elected-bar-chart');
  if(bCtx){
    _electedBarChart=new Chart(bCtx.getContext('2d'),{
      type:'bar',
      data:{labels,datasets:[{label:'Cadeiras',data:values,backgroundColor:colors.map(c=>c+'cc'),borderColor:colors,borderWidth:1,borderRadius:6}]},
      options:{responsive:true,maintainAspectRatio:false,indexAxis:'y',
        plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>` ${c.raw} cadeira${c.raw>1?'s':''}`}}},
        scales:{x:{grid:{color:'#2e3352'},ticks:{stepSize:1}},y:{grid:{display:false},ticks:{font:{size:10}}}}
      }
    });
  }

  if(_electedDonutChart){_electedDonutChart.destroy();_electedDonutChart=null;}
  const dCtx=document.getElementById('elected-donut-chart');
  if(dCtx){
    _electedDonutChart=new Chart(dCtx.getContext('2d'),{
      type:'doughnut',
      data:{labels,datasets:[{data:values,backgroundColor:colors,borderWidth:2,borderColor:'#1a1d27',hoverOffset:6}]},
      options:{responsive:true,maintainAspectRatio:false,cutout:'55%',
        plugins:{
          legend:{position:'right',labels:{font:{size:10},padding:8,boxWidth:10,color:'#8b93b8'}},
          tooltip:{callbacks:{label:c=>` ${c.raw} de ${total} (${(c.raw/total*100).toFixed(1)}%)`}}
        }
      }
    });
  }
}

function _buildElectedMatrix(){
  const cargos=['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL'];
  // Collect all parties that won at least 1 seat
  const allParties=new Set();
  cargos.forEach(c=>{
    const ed=ELECTED[c];
    if(ed)Object.keys(ed.by_party).forEach(p=>allParties.add(p));
  });
  // Sort by total seats desc
  const partyList=[...allParties].sort((a,b)=>{
    const ta=cargos.reduce((s,c)=>s+((ELECTED[c]||{}).by_party||{})[a]||0,0);
    const tb=cargos.reduce((s,c)=>s+((ELECTED[c]||{}).by_party||{})[b]||0,0);
    return tb-ta;
  });

  const tbody=document.getElementById('elected-matrix-body');
  tbody.innerHTML=partyList.map(pc=>{
    const p=_electedPartyInfo(pc);
    const cells=cargos.map(cargo=>{
      const seats=((ELECTED[cargo]||{}).by_party||{})[pc]||0;
      if(!seats)return '<td style="text-align:center;color:var(--text-muted)">—</td>';
      return `<td style="text-align:center"><span class="elected-seat-pill" style="background:${p.cor}22;color:${p.cor};border:1px solid ${p.cor}44">${seats}</span></td>`;
    }).join('');
    const total=cargos.reduce((s,c)=>s+((ELECTED[c]||{}).by_party||{})[pc]||0,0);
    return `<tr>
      <td>
        <div style="display:flex;align-items:center;gap:8px;">
          <div style="width:28px;height:28px;border-radius:6px;background:${p.cor};display:flex;align-items:center;justify-content:center;font-size:0.65rem;font-weight:800;color:#fff;flex-shrink:0">${p.sigla}</div>
          <div>
            <div style="font-weight:600;font-size:0.85rem;">${p.sigla}</div>
            <div style="font-size:0.7rem;color:var(--text-muted)">${p.nome}</div>
          </div>
        </div>
      </td>
      ${cells}
      <td style="text-align:center;font-weight:800;font-size:0.9rem;color:#fff">${total}</td>
    </tr>`;
  }).join('');
}

function _buildElectedPanels(){
  const cargos=['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL'];
  const icons={GOVERNADOR:'👑',SENADOR:'🏛️','DEPUTADO FEDERAL':'🇧🇷','DEPUTADO ESTADUAL':'📋'};
  const cargoColors={GOVERNADOR:'#4f6ef7',SENADOR:'#4fcf8c','DEPUTADO FEDERAL':'#f7934f','DEPUTADO ESTADUAL':'#f74f6e'};

  document.getElementById('elected-panels').innerHTML=cargos.map(cargo=>{
    const ed=ELECTED[cargo];
    if(!ed||!ed.candidates.length)return '';
    const cc=cargoColors[cargo];
    const nParties=Object.keys(ed.by_party).length;
    const cardsHTML=ed.candidates.map((c,i)=>{
      const p=_electedPartyInfo(c.party);
      return `<div class="elected-cand-card">
        <div class="elected-cand-num" style="color:${i<3?['#ffd700','#c0c0c0','#cd7f32'][i]:'var(--text-muted)'}">${i+1}</div>
        <div style="width:36px;height:36px;border-radius:9px;background:${p.cor};display:flex;align-items:center;justify-content:center;font-size:0.72rem;font-weight:800;color:#fff;flex-shrink:0">${p.sigla}</div>
        <div class="elected-cand-info">
          <div class="elected-cand-name" title="${tc(c.name)}">${tc(sh(c.name,28))}</div>
          <div class="elected-cand-votes">${fmt(c.votes)} votos &middot; ${p.nome}</div>
        </div>
      </div>`;
    }).join('');

    return `<div class="elected-cargo-panel">
      <div class="elected-cargo-header">
        <span style="font-size:1.2rem">${icons[cargo]}</span>
        <div>
          <div style="font-size:0.95rem;font-weight:700;color:#fff">${CARGO_LABEL[cargo]}</div>
          <div style="font-size:0.72rem;color:var(--text-muted)">${ed.seats} vaga${ed.seats>1?'s':', eleição majoritária'} &middot; ${nParties} partido${nParties>1?'s':''} &middot; ${ed.method==='dhondt'?"Método D\u2019Hondt":'Maioria simples'}</div>
        </div>
        <div style="margin-left:auto;display:flex;gap:6px;flex-wrap:wrap;">
          ${Object.entries(ed.by_party).sort((a,b)=>b[1]-a[1]).map(([pc,s])=>{
            const p=_electedPartyInfo(pc);
            return `<div style="display:flex;align-items:center;gap:5px;background:${p.cor}22;border:1px solid ${p.cor}44;border-radius:8px;padding:4px 10px;">
              <div style="width:20px;height:20px;border-radius:5px;background:${p.cor};display:flex;align-items:center;justify-content:center;font-size:0.6rem;font-weight:800;color:#fff">${p.sigla}</div>
              <span style="font-size:0.78rem;font-weight:700;color:${p.cor}">${s}</span>
            </div>`;
          }).join('')}
        </div>
      </div>
      <div class="elected-cargo-body">
        <div class="elected-cand-grid">${cardsHTML}</div>
      </div>
    </div>`;
  }).join('');
}

// ─── ANÁLISE POR PARTIDO ───
let _partyDonut=null, _partyMuniChart=null, _partyCargo='GOVERNADOR';

function _partyInfo(code){
  return PARTY.parties[code]||{nome:'Partido '+code,sigla:'P'+code,cor:'#4b5563'};
}
function _partyBadge(code,lg){
  var p=_partyInfo(code);
  var cls=lg?'party-badge party-badge-lg':'party-badge';
  return '<div class="'+cls+'" style="background:'+p.cor+'">'+p.sigla+'</div>';
}

function initPartySection(){
  document.getElementById('party-cargo-tabs').addEventListener('click',function(e){
    var btn=e.target.closest('.tab');
    if(!btn)return;
    document.querySelectorAll('#party-cargo-tabs .tab').forEach(function(t){t.classList.remove('active');});
    btn.classList.add('active');
    _partyCargo=btn.dataset.cargo;
    renderPartyOverview();
    _populatePartySelect();
    document.getElementById('party-detail').classList.add('hidden');
    document.getElementById('party-detail-placeholder').classList.remove('hidden');
  });
  renderPartyOverview();
  _populatePartySelect();
}

function _populatePartySelect(){
  var cargo=_partyCargo;
  var cargoPd=PARTY.cargos[cargo]||{};
  var sorted=Object.entries(cargoPd).sort(function(a,b){return b[1].total-a[1].total;});
  var sel=document.getElementById('party-select');
  sel.innerHTML='<option value="">-- Selecione --</option>'+
    sorted.map(function(e){
      var p=_partyInfo(e[0]);
      return '<option value="'+e[0]+'">'+p.sigla+' — '+p.nome+'</option>';
    }).join('');
}

function renderPartyOverview(){
  var cargo=_partyCargo;
  var cargoPd=PARTY.cargos[cargo]||{};
  var sorted=Object.entries(cargoPd).sort(function(a,b){return b[1].total-a[1].total;});
  var grandTotal=sorted.reduce(function(s,e){return s+e[1].total;},0);
  var maxV=sorted[0]?sorted[0][1].total:1;

  // Ranking list
  var medals=['🥇','🥈','🥉'];
  var listHTML=sorted.map(function(e,i){
    var code=e[0], pd=e[1], p=_partyInfo(code);
    var bar=(pd.total/maxV*100).toFixed(0);
    var pct=grandTotal>0?(pd.total/grandTotal*100).toFixed(1):0;
    var muniWon=Object.values(PARTY.muni_winner[cargo]||{}).filter(function(x){return x.party===code;}).length;
    return '<div class="party-row">'+
      '<span class="party-rank">'+(i<3?medals[i]:(i+1))+'</span>'+
      _partyBadge(code,false)+
      '<div class="party-name-col">'+
        '<div class="party-name-main">'+p.sigla+' <span style="font-weight:400;color:var(--text-muted);font-size:0.78rem">— '+p.nome+'</span></div>'+
        '<div class="party-name-sub">'+muniWon+' municípios vencidos</div>'+
      '</div>'+
      '<div class="party-bar-wrap"><div class="party-bar" style="width:'+bar+'%;background:'+p.cor+'"></div></div>'+
      '<span class="party-votes-col" style="color:'+p.cor+'">'+fmt(pd.total)+'</span>'+
      '<span class="party-pct-col">'+pct+'%</span>'+
    '</div>';
  }).join('');
  document.getElementById('party-ranking-list').innerHTML=listHTML||'<div style="color:var(--text-muted);padding:12px">Nenhum dado disponível.</div>';

  // Donut chart
  if(_partyDonut){_partyDonut.destroy();_partyDonut=null;}
  var top8=sorted.slice(0,8);
  var otherV=sorted.slice(8).reduce(function(s,e){return s+e[1].total;},0);
  var labels=top8.map(function(e){return _partyInfo(e[0]).sigla;});
  var values=top8.map(function(e){return e[1].total;});
  var colors=top8.map(function(e){return _partyInfo(e[0]).cor;});
  if(otherV>0){labels.push('Outros');values.push(otherV);colors.push('#4b5563');}
  var ctx=document.getElementById('party-donut-chart');
  if(ctx){
    _partyDonut=new Chart(ctx.getContext('2d'),{
      type:'doughnut',
      data:{labels:labels,datasets:[{data:values,backgroundColor:colors,borderWidth:2,borderColor:'#1a1d27',hoverOffset:6}]},
      options:{responsive:true,maintainAspectRatio:false,cutout:'58%',
        plugins:{
          legend:{position:'right',labels:{font:{size:10},padding:8,boxWidth:10,color:'#8b93b8'}},
          tooltip:{callbacks:{label:function(c){return ' '+fmt(c.raw)+' ('+(c.raw/grandTotal*100).toFixed(1)+'%)'; }}}
        }
      }
    });
  }

  // Municipality winner grid
  var winnerMap=PARTY.muni_winner[cargo]||{};
  var munis=Object.keys(winnerMap).sort();
  var gridHTML=munis.map(function(m){
    var w=winnerMap[m];
    var p=_partyInfo(w.party);
    var pct=w.total>0?(w.votes/w.total*100).toFixed(0):0;
    return '<div class="party-ov-card" title="'+tc(m)+' — '+p.nome+' '+fmt(w.votes)+' votos">'+
      '<div class="party-badge" style="background:'+p.cor+';width:34px;height:34px;border-radius:8px;font-size:0.7rem;">'+p.sigla+'</div>'+
      '<div class="party-ov-info">'+
        '<div class="party-ov-name">'+tc(m)+'</div>'+
        '<div class="party-ov-votes">'+fmt(w.votes)+' ('+pct+'%)</div>'+
      '</div>'+
    '</div>';
  }).join('');
  document.getElementById('party-muni-winner-grid').innerHTML=gridHTML;
}

function renderPartyDetail(){
  var code=document.getElementById('party-select').value;
  if(!code){
    document.getElementById('party-detail').classList.add('hidden');
    document.getElementById('party-detail-placeholder').classList.remove('hidden');
    return;
  }
  var cargo=_partyCargo;
  var pd=(PARTY.cargos[cargo]||{})[code];
  if(!pd){
    document.getElementById('party-detail').classList.add('hidden');
    document.getElementById('party-detail-placeholder').classList.remove('hidden');
    return;
  }
  document.getElementById('party-detail-placeholder').classList.add('hidden');
  document.getElementById('party-detail').classList.remove('hidden');

  var p=_partyInfo(code);
  var cargoPd=PARTY.cargos[cargo]||{};
  var allTotals=Object.values(cargoPd).reduce(function(s,x){return s+x.total;},0);
  var partyRank=Object.entries(cargoPd).sort(function(a,b){return b[1].total-a[1].total;}).findIndex(function(e){return e[0]===code;})+1;
  var totalParties=Object.keys(cargoPd).length;
  var statePct=allTotals>0?(pd.total/allTotals*100).toFixed(1):0;

  var winnerMap=PARTY.muni_winner[cargo]||{};
  var muniWon=Object.values(winnerMap).filter(function(x){return x.party===code;}).length;
  var muniPresent=Object.keys(pd.by_municipio).length;
  var totalMunis=DATA.municipios.length;

  // Hero
  document.getElementById('party-hero').innerHTML=
    '<div style="display:flex;align-items:center;gap:18px;background:var(--surface2);border-radius:14px;padding:18px 22px;border-left:4px solid '+p.cor+'">'+
      _partyBadge(code,true)+
      '<div style="flex:1;">'+
        '<div style="font-size:1.3rem;font-weight:800;color:#fff;">'+p.sigla+'</div>'+
        '<div style="font-size:0.82rem;color:var(--text-muted);margin-top:2px">'+p.nome+' &middot; '+cargo.toLowerCase()+'</div>'+
      '</div>'+
      '<div style="text-align:right;">'+
        '<div style="font-size:2rem;font-weight:900;color:'+p.cor+'">'+fmt(pd.total)+'</div>'+
        '<div style="font-size:0.78rem;color:var(--text-muted)">'+(partyRank)+'º partido &middot; '+statePct+'% dos votos</div>'+
      '</div>'+
    '</div>';

  // KPIs
  document.getElementById('party-kpis').innerHTML=
    '<div class="party-kpi"><div class="party-kpi-accent" style="background:'+p.cor+'"></div>'+
      '<div class="party-kpi-label">Total de Votos</div>'+
      '<div class="party-kpi-val" style="color:'+p.cor+'">'+fmt(pd.total)+'</div>'+
      '<div class="party-kpi-sub">'+statePct+'% &middot; '+partyRank+'º de '+totalParties+' partidos</div>'+
    '</div>'+
    '<div class="party-kpi"><div class="party-kpi-accent" style="background:#4fcf8c"></div>'+
      '<div class="party-kpi-label">Municípios Vencidos</div>'+
      '<div class="party-kpi-val" style="color:#4fcf8c">'+muniWon+'</div>'+
      '<div class="party-kpi-sub">'+muniPresent+' com votos de '+totalMunis+' total</div>'+
    '</div>'+
    '<div class="party-kpi"><div class="party-kpi-accent" style="background:#fbbf24"></div>'+
      '<div class="party-kpi-label">Candidatos</div>'+
      '<div class="party-kpi-val" style="color:#fbbf24">'+pd.candidates.length+'</div>'+
      '<div class="party-kpi-sub">com votos registrados</div>'+
    '</div>'+
    '<div class="party-kpi"><div class="party-kpi-accent" style="background:#a855f7"></div>'+
      '<div class="party-kpi-label">Maior Votação</div>'+
      '<div class="party-kpi-val" style="color:#a855f7">'+(pd.candidates[0]?fmt(pd.candidates[0][1]):'—')+'</div>'+
      '<div class="party-kpi-sub">'+(pd.candidates[0]?tc(sh(pd.candidates[0][0],22)):'—')+'</div>'+
    '</div>';

  // Municipality ranking
  var muniSorted=Object.entries(pd.by_municipio).sort(function(a,b){return b[1]-a[1];});
  var maxMuniV=muniSorted[0]?muniSorted[0][1]:1;
  var medals=['🥇','🥈','🥉'];
  document.getElementById('party-muni-ranking').innerHTML=muniSorted.slice(0,20).map(function(e,i){
    var muni=e[0], v=e[1];
    var won=winnerMap[muni]&&winnerMap[muni].party===code;
    var pct=winnerMap[muni]&&winnerMap[muni].total>0?(v/winnerMap[muni].total*100).toFixed(1):0;
    var bar=(v/maxMuniV*100).toFixed(0);
    return '<div class="party-cand-item">'+
      '<span style="width:22px;text-align:center;flex-shrink:0">'+(i<3?medals[i]:'<span style="font-size:0.75rem;color:var(--text-muted)">'+(i+1)+'</span>')+'</span>'+
      '<span style="font-size:0.65rem;flex-shrink:0">'+(won?'✅':'❌')+'</span>'+
      '<span style="flex:1;font-size:0.83rem;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin:0 6px">'+tc(muni)+'</span>'+
      '<div style="width:70px;background:rgba(255,255,255,0.05);border-radius:3px;height:4px;flex-shrink:0"><div style="width:'+bar+'%;height:4px;border-radius:3px;background:'+p.cor+'"></div></div>'+
      '<span style="font-size:0.8rem;font-weight:700;width:68px;text-align:right;flex-shrink:0">'+fmt(v)+'</span>'+
      '<span style="font-size:0.7rem;color:var(--text-muted);width:38px;text-align:right;flex-shrink:0">'+pct+'%</span>'+
    '</div>';
  }).join('');

  // Candidates ranking
  document.getElementById('party-cand-ranking').innerHTML=pd.candidates.slice(0,20).map(function(e,i){
    var cand=e[0], v=e[1];
    var bar=(v/pd.candidates[0][1]*100).toFixed(0);
    return '<div class="party-cand-item">'+
      '<span style="width:22px;text-align:center;flex-shrink:0">'+(i<3?medals[i]:'<span style="font-size:0.75rem;color:var(--text-muted)">'+(i+1)+'</span>')+'</span>'+
      '<span style="flex:1;font-size:0.82rem;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin:0 6px" title="'+tc(cand)+'">'+tc(sh(cand,26))+'</span>'+
      '<div style="width:70px;background:rgba(255,255,255,0.05);border-radius:3px;height:4px;flex-shrink:0"><div style="width:'+bar+'%;height:4px;border-radius:3px;background:'+p.cor+'"></div></div>'+
      '<span style="font-size:0.8rem;font-weight:700;width:68px;text-align:right;flex-shrink:0">'+fmt(v)+'</span>'+
    '</div>';
  }).join('');

  // Bar chart: top 15 municipalities
  if(_partyMuniChart){_partyMuniChart.destroy();_partyMuniChart=null;}
  var top15=muniSorted.slice(0,15);
  setTimeout(function(){
    var ctx=document.getElementById('party-muni-chart');
    if(!ctx)return;
    _partyMuniChart=new Chart(ctx.getContext('2d'),{
      type:'bar',
      data:{
        labels:top15.map(function(e){return tc(e[0]);}),
        datasets:[{
          label:'Votos',
          data:top15.map(function(e){return e[1];}),
          backgroundColor:p.cor+'bb',
          borderColor:p.cor,
          borderWidth:1,
          borderRadius:5
        }]
      },
      options:{
        responsive:true,maintainAspectRatio:false,
        plugins:{legend:{display:false},tooltip:{callbacks:{label:function(c){return ' '+fmt(c.raw)+' votos';}}}},
        scales:{
          y:{grid:{color:'#2e3352'},ticks:{callback:function(v){return v>=1000?(v/1000).toFixed(0)+'k':v;}}},
          x:{grid:{display:false},ticks:{maxRotation:45,font:{size:9}}}
        }
      }
    });
  },40);
}

// ─── ANÁLISE INDIVIDUAL ───
function updateAiCandidates(){
  const cargo=document.getElementById('ai-cargo').value;
  const sel=document.getElementById('ai-candidate');
  sel.innerHTML=DATA.cargos[cargo].ranking.map(([n])=>`<option value="${n}">${tc(n)}</option>`).join('');
  const muniSel=document.getElementById('ai-muni-filter');
  muniSel.innerHTML='<option value="">-- Selecione um município --</option>'+
    [...DATA.municipios].sort().map(m=>`<option value="${m}">${tc(m)}</option>`).join('');
  renderAnaliseIndividual();
}

function renderAnaliseIndividual(){
  const cargo=document.getElementById('ai-cargo').value;
  const cand=document.getElementById('ai-candidate').value;
  if(!cand){
    document.getElementById('ai-placeholder').classList.remove('hidden');
    document.getElementById('ai-results').classList.add('hidden');
    return;
  }
  document.getElementById('ai-placeholder').classList.add('hidden');
  document.getElementById('ai-results').classList.remove('hidden');

  const d=DATA.cargos[cargo];
  const color=CARGO_COLORS[cargo];
  const byMuni=d.by_municipio[cand]||{};
  const totalValid=DATA.totals[cargo].validos;
  const allRanking=d.ranking;
  const myRank=allRanking.findIndex(([n])=>n===cand)+1;
  const totalCands=allRanking.length;

  // Votes per municipality — sorted
  const muniVotes=DATA.municipios.map(m=>({m,v:byMuni[m]||0})).filter(x=>x.v>0).sort((a,b)=>b.v-a.v);
  const totalVotes=muniVotes.reduce((s,x)=>s+x.v,0);
  const topMuni=muniVotes[0]||null;
  const bottomMuni=muniVotes[muniVotes.length-1]||null;

  // Municipalities won — reuse precomputeMapData
  const muniData=precomputeMapData(cargo);
  const muniWon=Object.values(muniData).filter(x=>x.winner===cand).length;
  const muniCount=muniVotes.length;
  const winRate=muniCount>0?(muniWon/muniCount*100).toFixed(1):0;
  const statePct=totalValid>0?(totalVotes/totalValid*100).toFixed(1):0;

  // KPI cards
  document.getElementById('ai-kpis').innerHTML=`
    <div class="ai-kpi"><div class="ai-kpi-accent" style="background:${color}"></div>
      <div class="ai-kpi-label">Total de Votos</div>
      <div class="ai-kpi-val" style="color:${color}">${fmt(totalVotes)}</div>
      <div class="ai-kpi-sub">${statePct}% dos votos válidos &middot; ${myRank}º de ${totalCands}</div>
    </div>
    <div class="ai-kpi"><div class="ai-kpi-accent" style="background:#4fcf8c"></div>
      <div class="ai-kpi-label">Melhor Município</div>
      <div class="ai-kpi-val" style="color:#4fcf8c">${topMuni?fmt(topMuni.v):'—'}</div>
      <div class="ai-kpi-sub">${topMuni?tc(topMuni.m):'—'}</div>
    </div>
    <div class="ai-kpi"><div class="ai-kpi-accent" style="background:#f74f6e"></div>
      <div class="ai-kpi-label">Pior Município (com votos)</div>
      <div class="ai-kpi-val" style="color:#f74f6e">${bottomMuni?fmt(bottomMuni.v):'—'}</div>
      <div class="ai-kpi-sub">${bottomMuni?tc(bottomMuni.m):'—'}</div>
    </div>
    <div class="ai-kpi"><div class="ai-kpi-accent" style="background:#fbbf24"></div>
      <div class="ai-kpi-label">Municípios Vencidos</div>
      <div class="ai-kpi-val" style="color:#fbbf24">${muniWon}</div>
      <div class="ai-kpi-sub">${winRate}% vitórias &middot; ${muniCount} com votos</div>
    </div>`;

  // Top 5 best / worst
  const maxV=muniVotes[0]?muniVotes[0].v:1;
  function aiTop5HTML(items,accent){
    const medals=['🥇','🥈','🥉'];
    return items.map(({m,v},i)=>{
      const md=muniData[m];
      const total=md?md.total:v;
      const share=total>0?(v/total*100).toFixed(1):0;
      const bar=(v/maxV*100).toFixed(0);
      const won=md&&md.winner===cand;
      return `<div class="ai-top5-item">
        <span style="width:22px;text-align:center;flex-shrink:0">${i<3&&accent==='#4fcf8c'?medals[i]:`<span style="font-size:0.75rem;color:var(--text-muted)">${i+1}</span>`}</span>
        <span style="flex:1;font-size:0.83rem;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${tc(m)}">${tc(m)}</span>
        <span style="font-size:0.65rem;margin-right:4px;flex-shrink:0">${won?'✅':'❌'}</span>
        <div style="width:60px;background:rgba(255,255,255,0.05);border-radius:3px;height:4px;flex-shrink:0"><div style="width:${bar}%;height:4px;border-radius:3px;background:${accent}"></div></div>
        <span style="font-size:0.8rem;font-weight:700;width:64px;text-align:right;flex-shrink:0">${fmt(v)}</span>
        <span style="font-size:0.7rem;color:var(--text-muted);width:38px;text-align:right;flex-shrink:0">${share}%</span>
      </div>`;
    }).join('');
  }
  document.getElementById('ai-top5-best').innerHTML=aiTop5HTML(muniVotes.slice(0,5),'#4fcf8c');
  document.getElementById('ai-top5-worst').innerHTML=aiTop5HTML([...muniVotes].slice(-5).reverse(),'#f74f6e');

  // SWOT
  renderAiSwot(cargo,cand,d,byMuni,muniVotes,myRank,totalVotes,totalValid,muniWon,muniCount,muniData);
  // Clear muni drill
  document.getElementById('ai-muni-content').innerHTML='';
  document.getElementById('ai-pdf-area').classList.remove('hidden');
}

function renderAiMuniDrill(){
  const muni=document.getElementById('ai-muni-filter').value;
  const cargo=document.getElementById('ai-cargo').value;
  const cand=document.getElementById('ai-candidate').value;
  const el=document.getElementById('ai-muni-content');
  if(!muni||!cand){el.innerHTML='';return;}

  const d=DATA.cargos[cargo];
  const color=CARGO_COLORS[cargo];
  const byMuni=d.by_municipio[cand]||{};
  const myVotes=byMuni[muni]||0;

  const allInMuni=d.ranking.map(([n])=>({n,v:(d.by_municipio[n]||{})[muni]||0}))
    .filter(x=>x.v>0).sort((a,b)=>b.v-a.v);

  if(!allInMuni.length){
    el.innerHTML='<div style="text-align:center;color:var(--text-muted);padding:20px;margin-top:14px">Nenhum voto registrado neste município para o cargo selecionado.</div>';
    return;
  }

  const total=allInMuni.reduce((s,x)=>s+x.v,0);
  const winner=allInMuni[0];
  const myRankInMuni=allInMuni.findIndex(x=>x.n===cand)+1;
  const isWinner=myRankInMuni===1;
  const diff=winner.v-myVotes;
  const diffPct=total>0?(diff/total*100).toFixed(1):0;
  const rivals=allInMuni.filter(x=>x.n!==cand);
  const strongest=rivals[0]||null;
  const weakest=rivals[rivals.length-1]||null;
  const medals=['🥇','🥈','🥉'];

  const top5HTML=allInMuni.slice(0,5).map((x,i)=>{
    const xPct=(x.v/total*100).toFixed(1);
    const xBar=(x.v/allInMuni[0].v*100).toFixed(0);
    const isMe=x.n===cand;
    return `<div class="muni-bar-row" ${isMe?'style="background:rgba(251,191,36,0.07);border-radius:6px;padding:7px 6px;margin:0 -6px"':''}>
      <span style="width:22px;text-align:center;flex-shrink:0">${i<3?medals[i]:`<span style="font-size:0.75rem;color:var(--text-muted)">${i+1}</span>`}</span>
      <span style="flex:1;font-size:0.82rem;font-weight:${isMe?700:400};overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin:0 8px;color:${isMe?'#fbbf24':'inherit'}" title="${tc(x.n)}">${tc(sh(x.n,24))}</span>
      <div style="width:70px;background:rgba(255,255,255,0.05);border-radius:3px;height:4px;flex-shrink:0"><div style="width:${xBar}%;height:4px;border-radius:3px;background:${isMe?'#fbbf24':color}"></div></div>
      <span style="font-size:0.8rem;font-weight:700;width:60px;text-align:right;flex-shrink:0">${fmt(x.v)}</span>
      <span style="font-size:0.7rem;color:var(--text-muted);width:38px;text-align:right;flex-shrink:0">${xPct}%</span>
    </div>`;
  }).join('');

  el.innerHTML=`<div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:18px;">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:16px;">
      <div style="font-size:0.68rem;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:${color};margin-bottom:10px;">📊 Desempenho em ${tc(muni)}</div>
      <div style="display:flex;gap:16px;align-items:flex-start;margin-bottom:12px;">
        <div>
          <div style="font-size:1.8rem;font-weight:800;color:${isWinner?'#4fcf8c':color};line-height:1">${myVotes>0?fmt(myVotes):'Sem votos'}</div>
          <div style="font-size:0.72rem;color:var(--text-muted);margin-top:3px">${total>0?(myVotes/total*100).toFixed(1)+'% dos votos':'—'} &middot; ${myRankInMuni>0?myRankInMuni+'º lugar':'sem posição'}</div>
        </div>
        <div style="border-left:1px solid var(--border);padding-left:14px;">
          <div style="font-size:1rem;font-weight:700;color:${isWinner?'#4fcf8c':'#f74f6e'}">${isWinner?'✅ VENCEDOR':'❌ PERDEU'}</div>
          <div style="font-size:0.74rem;color:var(--text-muted);margin-top:4px;line-height:1.4">${isWinner?'Melhor desempenho local':`Déficit de ${fmt(diff)} votos (${diffPct}%)`}</div>
        </div>
      </div>
      ${!isWinner&&myVotes>0?`<div style="background:rgba(247,79,110,0.08);border:1px solid rgba(247,79,110,0.2);border-radius:8px;padding:10px;font-size:0.8rem;">
        <div style="color:#f74f6e;font-weight:600;margin-bottom:4px;">🏆 Vencedor: ${tc(sh(winner.n,26))}</div>
        <div style="color:var(--text-muted)">${fmt(winner.v)} votos &middot; ${(winner.v/total*100).toFixed(1)}% &middot; vantagem de ${fmt(diff)}</div>
      </div>`:''}
      ${!isWinner&&myVotes===0?`<div style="background:rgba(247,79,110,0.08);border:1px solid rgba(247,79,110,0.2);border-radius:8px;padding:10px;font-size:0.8rem;color:var(--text-muted)">Candidato sem votos registrados neste município.</div>`:''}
    </div>
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:16px;">
      <div style="font-size:0.68rem;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-bottom:12px;">⚔️ Adversários no Município</div>
      ${strongest?`<div style="display:flex;align-items:flex-start;gap:10px;padding:10px;background:rgba(247,79,110,0.07);border-radius:8px;margin-bottom:8px;">
        <span style="font-size:1.2rem;flex-shrink:0">😈</span>
        <div>
          <div style="font-size:0.68rem;color:#f74f6e;font-weight:700;text-transform:uppercase;margin-bottom:2px">Mais forte</div>
          <div style="font-size:0.85rem;font-weight:600">${tc(sh(strongest.n,26))}</div>
          <div style="font-size:0.74rem;color:var(--text-muted)">${fmt(strongest.v)} votos &middot; ${(strongest.v/total*100).toFixed(1)}%${myVotes>0&&strongest.v>myVotes?` &middot; supera por ${fmt(strongest.v-myVotes)}`:''}</div>
        </div>
      </div>`:'<div style="color:var(--text-muted);font-size:0.82rem">Sem adversários identificados.</div>'}
      ${weakest&&weakest.n!==strongest?.n?`<div style="display:flex;align-items:flex-start;gap:10px;padding:10px;background:rgba(79,207,140,0.07);border-radius:8px;">
        <span style="font-size:1.2rem;flex-shrink:0">😌</span>
        <div>
          <div style="font-size:0.68rem;color:#4fcf8c;font-weight:700;text-transform:uppercase;margin-bottom:2px">Mais fraco</div>
          <div style="font-size:0.85rem;font-weight:600">${tc(sh(weakest.n,26))}</div>
          <div style="font-size:0.74rem;color:var(--text-muted)">${fmt(weakest.v)} votos &middot; ${(weakest.v/total*100).toFixed(1)}%</div>
        </div>
      </div>`:''}
    </div>
  </div>
  <div style="margin-top:18px;">
    <div style="font-size:0.72rem;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-bottom:10px;">Top 5 Candidatos em ${tc(muni)} &middot; ${fmt(total)} votos totais &middot; ${allInMuni.length} candidatos</div>
    ${top5HTML}
  </div>`;
}

function renderAiSwot(cargo,cand,d,byMuni,muniVotes,myRank,totalVotes,totalValid,muniWon,muniCount,muniData){
  const color=CARGO_COLORS[cargo];
  const totalCands=d.ranking.length;
  const totalMunis=DATA.municipios.length;
  const winRate=muniCount>0?muniWon/muniCount:0;
  const statePct=totalValid>0?totalVotes/totalValid:0;

  // Per-municipality competitive analysis
  const muniStats=DATA.municipios.map(m=>{
    const md=muniData[m];
    if(!md)return null;
    const myV=byMuni[m]||0;
    const gap=myV>0?(md.winnerVotes-myV)/md.total:1;
    const myShare=md.total>0?myV/md.total:0;
    return{m,myV,total:md.total,winner:md.winner,winnerV:md.winnerVotes,gap,myShare,
      myRankM:md.ranked.findIndex(x=>x.n===cand)+1||0};
  }).filter(Boolean);

  const closeLosses=muniStats.filter(x=>x.myRankM===2&&x.gap<0.15&&x.myV>0).sort((a,b)=>a.gap-b.gap);
  const dominantWins=muniStats.filter(x=>x.winner===cand&&x.myShare>0.6).sort((a,b)=>b.myShare-a.myShare);
  const lowPresence=muniStats.filter(x=>x.myV>0&&x.myShare<0.05).sort((a,b)=>b.total-a.total);
  const rivalDominated=muniStats.filter(x=>x.winner!==cand&&x.winnerV/x.total>0.6&&x.myV>0).sort((a,b)=>b.total-a.total);
  const highValueMissed=muniStats.filter(x=>x.winner!==cand&&x.total>1000&&x.myShare<0.1).sort((a,b)=>b.total-a.total);
  const top5Conc=muniVotes.slice(0,5).reduce((s,x)=>s+x.v,0);
  const concPct=totalVotes>0?(top5Conc/totalVotes*100).toFixed(0):0;

  // Strengths
  const S=[];
  if(myRank===1)S.push(`Candidato líder absoluto com ${fmt(totalVotes)} votos (${(statePct*100).toFixed(1)}% dos votos válidos do estado).`);
  else if(myRank<=3)S.push(`${myRank}º colocado entre ${totalCands} candidatos ao cargo, com ${fmt(totalVotes)} votos (${(statePct*100).toFixed(1)}% dos votos válidos).`);
  if(winRate>0.5)S.push(`Alta taxa de vitória: ganhou em ${muniWon} de ${muniCount} municípios com votos (${(winRate*100).toFixed(0)}%).`);
  if(dominantWins.length>0)S.push(`Domínio expressivo em ${dominantWins.length} município${dominantWins.length>1?'s':''} com mais de 60% dos votos — ex.: ${tc(dominantWins[0].m)} (${(dominantWins[0].myShare*100).toFixed(0)}%).`);
  if(muniCount>=totalMunis*0.9)S.push(`Ampla presença territorial: obteve votos em ${muniCount} dos ${totalMunis} municípios (${(muniCount/totalMunis*100).toFixed(0)}%).`);
  if(statePct>0.3)S.push(`Reconhecimento estadual consolidado: mais de 30% dos votos válidos capturados.`);
  if(!S.length)S.push(`Presença registrada em ${muniCount} municípios do estado.`);

  // Weaknesses
  const W=[];
  if(myRank>Math.ceil(totalCands/2))W.push(`Posição baixa no ranking geral: ${myRank}º de ${totalCands} candidatos — abaixo da mediana.`);
  if(winRate<0.2&&muniCount>0)W.push(`Baixa taxa de vitória municipal: apenas ${muniWon} vitória${muniWon!==1?'s':''} em ${muniCount} municípios com votos (${(winRate*100).toFixed(0)}%).`);
  if(lowPresence.length>10)W.push(`Presença marginal (< 5% dos votos) em ${lowPresence.length} municípios — risco de irrelevância política local.`);
  if(top5Conc/totalVotes>0.5)W.push(`Alta concentração geográfica: os 5 maiores municípios concentram ${concPct}% dos votos — dependência territorial elevada.`);
  if(muniCount<totalMunis*0.5)W.push(`Cobertura territorial limitada: sem votos em ${totalMunis-muniCount} municípios (${(((totalMunis-muniCount)/totalMunis)*100).toFixed(0)}% do estado).`);
  if(!W.length)W.push(`Nenhuma fraqueza estrutural crítica identificada — candidato com desempenho equilibrado no estado.`);

  // Opportunities
  const O=[];
  if(closeLosses.length>0)O.push(`${closeLosses.length} município${closeLosses.length>1?'s com derrotas':' com derrota'} por menos de 15% — território recuperável com campanha direcionada: ${closeLosses.slice(0,2).map(x=>tc(x.m)).join(', ')}.`);
  if(highValueMissed.length>0)O.push(`${highValueMissed.length} município${highValueMissed.length>1?'s':''} de alto volume eleitoral com baixa penetração (< 10%) — potencial significativo de crescimento.`);
  const noVoteMunis=totalMunis-muniCount;
  if(noVoteMunis>0)O.push(`${noVoteMunis} município${noVoteMunis>1?'s':''} sem nenhum voto registrado: território ainda não explorado para expansão de campanha.`);
  if(closeLosses.length===0&&winRate>0&&winRate<0.5)O.push(`Base local estabelecida em ${muniWon} municípios: expansão para municípios vizinhos com perfil eleitoral similar.`);
  if(!O.length)O.push(`Consolidar fortalezas e mapear municípios adjacentes com perfil eleitoral favorável para expansão orgânica.`);

  // Threats
  const T=[];
  if(rivalDominated.length>0){
    const rc={};
    rivalDominated.forEach(x=>{rc[x.winner]=(rc[x.winner]||0)+1;});
    const mr=Object.entries(rc).sort((a,b)=>b[1]-a[1])[0];
    T.push(`${tc(mr[0])} domina com mais de 60% dos votos em ${mr[1]} município${mr[1]>1?'s':''} — território com resistência consolidada.`);
  }
  if(myRank>1){
    const leader=d.ranking[0];
    const gap=leader[1]-totalVotes;
    T.push(`O líder ${tc(sh(leader[0],22))} tem vantagem de ${fmt(gap)} votos — diferença ${gap>totalVotes*0.5?'muito ampla':'substancial'} a superar.`);
  }
  if(lowPresence.length>5)T.push(`Baixa penetração em ${lowPresence.length} municípios com eleitorado ativo pode indicar resistência estrutural ou baixa visibilidade.`);
  if(!T.length)T.push(`Monitorar movimentos dos adversários nos municípios-chave para preservar o domínio local conquistado.`);

  const swotColors={S:'#4fcf8c',W:'#f74f6e',O:'#4f6ef7',T:'#fbbf24'};
  function swotCell(cls,icon,label,eng,items,clr){
    return `<div class="swot-cell ${cls}">
      <div class="swot-title" style="color:${clr}">${icon} ${label} <span style="font-size:0.68rem;opacity:0.6;font-weight:400;text-transform:none;letter-spacing:0">(${eng})</span></div>
      ${items.map(s=>`<div class="swot-item"><div class="swot-bullet" style="background:${clr}"></div><span>${s}</span></div>`).join('')}
    </div>`;
  }
  document.getElementById('ai-swot').innerHTML=
    swotCell('swot-s','💪','Forças','Strengths',S,swotColors.S)+
    swotCell('swot-w','⚠️','Fraquezas','Weaknesses',W,swotColors.W)+
    swotCell('swot-o','🚀','Oportunidades','Opportunities',O,swotColors.O)+
    swotCell('swot-t','⚡','Ameaças','Threats',T,swotColors.T);
}

// ─── PDF EXPORT ───
function exportCandidatePDF(cargoId,candId){
  const cargo=document.getElementById(cargoId).value;
  const cand=document.getElementById(candId).value;
  if(!cand){alert('Selecione um candidato primeiro.');return;}
  if(typeof window.jspdf==='undefined'){alert('Biblioteca PDF não carregada. Verifique sua conexão com a internet.');return;}
  const {jsPDF}=window.jspdf;
  const doc=new jsPDF('p','mm','a4');
  const PW=210,PH=297,ML=14,MR=14,CW=PW-ML-MR;
  let y=0;
  const now=new Date().toLocaleString('pt-BR',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'});
  const fmtN=n=>n.toLocaleString('pt-BR');
  const pctN=(v,t)=>t>0?(v/t*100).toFixed(1)+'%':'—';
  const tcN=s=>s.split(' ').map(w=>w.charAt(0).toUpperCase()+w.slice(1).toLowerCase()).join(' ');
  const truncN=(s,m)=>s.length>m?s.slice(0,m)+'…':s;
  const CRGB={'GOVERNADOR':[79,110,247],'SENADOR':[79,207,140],'DEPUTADO FEDERAL':[247,147,79],'DEPUTADO ESTADUAL':[247,79,110]};
  const [R,G,B]=CRGB[cargo]||[79,110,247];
  const d=DATA.cargos[cargo];
  const t=DATA.totals[cargo];
  const myVotes=d.ranking.find(([n])=>n===cand)?.[1]||0;
  const myRank=d.ranking.findIndex(([n])=>n===cand)+1;
  const totalCands=d.ranking.length;
  const statePct=t.validos>0?(myVotes/t.validos*100).toFixed(2):'0';
  const byMuni=d.by_municipio[cand]||{};
  const byZona=d.by_zona[cand]||{};
  const muniList=DATA.municipios.map(m=>({m,v:byMuni[m]||0})).filter(x=>x.v>0).sort((a,b)=>b.v-a.v);
  const muniDetails=muniList.map(({m,v})=>{
    const ranked=d.ranking.map(([n])=>({n,v:(d.by_municipio[n]||{})[m]||0})).filter(x=>x.v>0).sort((a,b)=>b.v-a.v);
    const totalMuni=ranked.reduce((s,x)=>s+x.v,0);
    const pos=ranked.findIndex(x=>x.n===cand)+1;
    return{m,v,pos,totalMuni,won:pos===1};
  });
  const muniWon=muniDetails.filter(x=>x.won).length;
  const muniCount=muniDetails.length;
  const winRate=muniCount>0?(muniWon/muniCount*100).toFixed(1):'0';
  const top5Votes=muniList.slice(0,5).reduce((s,x)=>s+x.v,0);
  const top5Pct=myVotes>0?(top5Votes/myVotes*100).toFixed(1):'0';

  // ── Header ──
  doc.setFillColor(R,G,B);
  doc.rect(0,0,PW,30,'F');
  doc.setFillColor(20,24,40);
  doc.rect(0,0,52,30,'F');
  doc.setFillColor(R,G,B);
  doc.roundedRect(ML,7,28,16,2,2,'F');
  doc.setTextColor(255,255,255);
  doc.setFontSize(6.5);doc.setFont('helvetica','bold');
  doc.text('DASHBOARD',ML+14,12,{align:'center'});
  doc.text('ELEITORAL',ML+14,16,{align:'center'});
  doc.text('PIAUÍ 2022',ML+14,20,{align:'center'});
  doc.setFontSize(14);doc.setFont('helvetica','bold');
  doc.text('Relatório por Candidato',56,13);
  doc.setFontSize(8.5);doc.setFont('helvetica','normal');
  doc.text('Eleições Gerais Estaduais · 2 de outubro de 2022 · Estado do Piauí',56,20);
  doc.setFontSize(7.5);doc.setTextColor(215,220,255);
  doc.text('Gerado em '+now,PW-MR,25,{align:'right'});
  y=38;

  // ── Candidate hero ──
  doc.setFillColor(243,246,255);doc.setDrawColor(R,G,B);doc.setLineWidth(0.4);
  doc.roundedRect(ML,y,CW,36,3,3,'FD');
  doc.setFillColor(R,G,B);doc.rect(ML,y,3.5,36,'F');
  doc.setTextColor(12,18,48);doc.setFontSize(16);doc.setFont('helvetica','bold');
  doc.text(truncN(tcN(cand),48),ML+7,y+11);
  doc.setFontSize(8.5);doc.setFont('helvetica','normal');doc.setTextColor(R,G,B);
  doc.text(cargo,ML+7,y+19);
  doc.setFontSize(7.5);doc.setTextColor(90,100,130);
  doc.text(`${myRank}º de ${totalCands} candidatos  ·  ${muniCount} municípios com votos  ·  ${muniWon} municípios vencidos`,ML+7,y+27);
  doc.setTextColor(12,18,48);doc.setFontSize(22);doc.setFont('helvetica','bold');
  doc.text(fmtN(myVotes),PW-MR-2,y+14,{align:'right'});
  doc.setFontSize(8.5);doc.setFont('helvetica','normal');doc.setTextColor(70,80,110);
  doc.text('votos totais',PW-MR-2,y+21,{align:'right'});
  doc.setFontSize(8);doc.setTextColor(R,G,B);
  doc.text(`${statePct}% dos votos válidos do estado`,PW-MR-2,y+29,{align:'right'});
  y+=43;

  // ── KPI boxes ──
  const kpis=[
    {label:'Municípios com Votos',val:`${muniCount} / 224`,sub:`${(muniCount/224*100).toFixed(0)}% de presença`},
    {label:'Municípios Vencidos',val:String(muniWon),sub:`Taxa de vitória: ${winRate}%`},
    {label:'Conc. Top 5 Municípios',val:`${top5Pct}%`,sub:muniList[0]?`Melhor: ${truncN(tcN(muniList[0].m),16)}`:'—'},
    {label:'Votos no 1º Município',val:muniList[0]?fmtN(muniList[0].v):'—',sub:muniList[0]?truncN(tcN(muniList[0].m),16):'—'},
  ];
  const kpiW=(CW-9)/4;
  kpis.forEach((k,i)=>{
    const kx=ML+i*(kpiW+3);
    doc.setFillColor(236,241,255);doc.setDrawColor(205,213,235);doc.setLineWidth(0.25);
    doc.roundedRect(kx,y,kpiW,23,2,2,'FD');
    doc.setFillColor(R,G,B);doc.rect(kx,y,kpiW,1.8,'F');
    doc.setTextColor(85,95,125);doc.setFontSize(6.5);doc.setFont('helvetica','normal');
    doc.text(k.label,kx+kpiW/2,y+8,{align:'center',maxWidth:kpiW-3});
    doc.setTextColor(12,18,48);doc.setFontSize(11);doc.setFont('helvetica','bold');
    doc.text(k.val,kx+kpiW/2,y+15.5,{align:'center'});
    doc.setTextColor(100,110,140);doc.setFontSize(6.5);doc.setFont('helvetica','normal');
    doc.text(k.sub,kx+kpiW/2,y+21,{align:'center',maxWidth:kpiW-3});
  });
  y+=29;

  // ── Votos por Município table ──
  doc.setFontSize(11);doc.setFont('helvetica','bold');doc.setTextColor(R,G,B);
  doc.text('Votos por Município',ML,y);
  doc.setFontSize(7.5);doc.setFont('helvetica','normal');doc.setTextColor(110,120,150);
  doc.text(`${muniCount} municípios · ordenados por total de votos`,ML,y+5);
  y+=8;
  const muniRows=muniDetails.map(({m,v,pos,totalMuni,won},idx)=>[
    String(idx+1),tcN(m),fmtN(v),pctN(v,totalMuni),`${pos}º`,won?'✓':'—'
  ]);
  doc.autoTable({
    head:[['#','Município','Votos','% no Município','Posição','Venceu']],
    body:muniRows,
    startY:y,
    styles:{fontSize:8.2,cellPadding:{top:2.8,bottom:2.8,left:3.5,right:3.5},font:'helvetica',textColor:[18,26,54]},
    headStyles:{fillColor:[R,G,B],textColor:[255,255,255],fontStyle:'bold',fontSize:8.2},
    alternateRowStyles:{fillColor:[245,248,255]},
    columnStyles:{0:{halign:'center',cellWidth:9},1:{cellWidth:68},2:{halign:'right',cellWidth:28},3:{halign:'right',cellWidth:28},4:{halign:'center',cellWidth:16},5:{halign:'center',cellWidth:13}},
    margin:{left:ML,right:MR},
    theme:'grid',
    didDrawPage:data=>{
      if(data.pageNumber>1){
        doc.setFillColor(R,G,B);doc.rect(0,0,PW,10,'F');
        doc.setTextColor(255,255,255);doc.setFontSize(7.5);doc.setFont('helvetica','bold');
        doc.text(`${truncN(tcN(cand),42)} — ${cargo}`,ML,6.5);
        doc.text('Dashboard Eleitoral Piauí 2022',PW-MR,6.5,{align:'right'});
      }
    }
  });
  y=doc.lastAutoTable.finalY+12;
  if(y>232){doc.addPage();y=20;}

  // ── Votos por Zona Eleitoral table ──
  const zonaList=Object.entries(byZona).sort((a,b)=>b[1]-a[1]);
  if(zonaList.length>0){
    doc.setFontSize(11);doc.setFont('helvetica','bold');doc.setTextColor(R,G,B);
    doc.text('Votos por Zona Eleitoral',ML,y);
    doc.setFontSize(7.5);doc.setFont('helvetica','normal');doc.setTextColor(110,120,150);
    doc.text(`${zonaList.length} zonas eleitorais`,ML,y+5);
    y+=8;
    const zonaRows=zonaList.map(([zona,votes],idx)=>{
      const allInZona=d.ranking.map(([n])=>({n,v:(d.by_zona[n]||{})[zona]||0})).filter(x=>x.v>0).sort((a,b)=>b.v-a.v);
      const totalZona=allInZona.reduce((s,x)=>s+x.v,0);
      const pos=allInZona.findIndex(x=>x.n===cand)+1;
      return[String(idx+1),`Zona ${zona}`,fmtN(votes),pctN(votes,totalZona),`${pos}º`];
    });
    doc.autoTable({
      head:[['#','Zona','Votos','% na Zona','Posição']],
      body:zonaRows,
      startY:y,
      styles:{fontSize:8.2,cellPadding:{top:2.8,bottom:2.8,left:3.5,right:3.5},font:'helvetica',textColor:[18,26,54]},
      headStyles:{fillColor:[R,G,B],textColor:[255,255,255],fontStyle:'bold',fontSize:8.2},
      alternateRowStyles:{fillColor:[245,248,255]},
      columnStyles:{0:{halign:'center',cellWidth:9},1:{cellWidth:50},2:{halign:'right',cellWidth:30},3:{halign:'right',cellWidth:30},4:{halign:'center',cellWidth:20}},
      margin:{left:ML,right:MR},
      theme:'grid'
    });
  }

  // ── Footer ──
  const pageCount=doc.internal.getNumberOfPages();
  for(let i=1;i<=pageCount;i++){
    doc.setPage(i);
    doc.setDrawColor(195,200,225);doc.setLineWidth(0.3);doc.line(ML,PH-8,PW-MR,PH-8);
    doc.setFontSize(7);doc.setFont('helvetica','normal');doc.setTextColor(150,158,185);
    doc.text(`Pág. ${i} de ${pageCount}`,ML,PH-4.5);
    doc.text('Dashboard Eleitoral Piauí 2022  ·  Fonte: Tribunal Superior Eleitoral (TSE)',PW/2,PH-4.5,{align:'center'});
    doc.text(now,PW-MR,PH-4.5,{align:'right'});
  }
  doc.save(`candidato_${cand.replace(/[^A-Z0-9]/gi,'_')}_${cargo.replace(/ /g,'_')}.pdf`);
}

function exportMuniPDF(muniSelId){
  const muni=document.getElementById(muniSelId).value;
  if(!muni){alert('Selecione um município primeiro.');return;}
  if(typeof window.jspdf==='undefined'){alert('Biblioteca PDF não carregada. Verifique sua conexão com a internet.');return;}
  const {jsPDF}=window.jspdf;
  const doc=new jsPDF('p','mm','a4');
  const PW=210,PH=297,ML=14,MR=14,CW=PW-ML-MR;
  const now=new Date().toLocaleString('pt-BR',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'});
  const fmtN=n=>n.toLocaleString('pt-BR');
  const pctN=(v,t)=>t>0?(v/t*100).toFixed(1)+'%':'—';
  const tcN=s=>s.split(' ').map(w=>w.charAt(0).toUpperCase()+w.slice(1).toLowerCase()).join(' ');
  const truncN=(s,m)=>s.length>m?s.slice(0,m)+'…':s;
  const CARGOS=['GOVERNADOR','SENADOR','DEPUTADO FEDERAL','DEPUTADO ESTADUAL'];
  const CRGB={'GOVERNADOR':[79,110,247],'SENADOR':[79,207,140],'DEPUTADO FEDERAL':[247,147,79],'DEPUTADO ESTADUAL':[247,79,110]};
  const CLABEL={'GOVERNADOR':'Governador','SENADOR':'Senador','DEPUTADO FEDERAL':'Deputado Federal','DEPUTADO ESTADUAL':'Deputado Estadual'};

  // ── Header ──
  doc.setFillColor(20,24,40);doc.rect(0,0,PW,30,'F');
  doc.setFillColor(79,110,247);doc.rect(0,0,4,30,'F');
  doc.setTextColor(255,255,255);doc.setFontSize(14);doc.setFont('helvetica','bold');
  doc.text('Relatório por Município',ML+4,13);
  doc.setFontSize(8.5);doc.setFont('helvetica','normal');
  doc.text('Dashboard Eleitoral Piauí · Eleições Gerais 2022 · Fonte: TSE',ML+4,20);
  doc.setFontSize(7.5);doc.setTextColor(175,182,220);
  doc.text('Gerado em '+now,PW-MR,25,{align:'right'});
  let y=38;

  // ── Municipality name card ──
  doc.setFillColor(236,241,255);doc.setDrawColor(79,110,247);doc.setLineWidth(0.5);
  doc.roundedRect(ML,y,CW,22,3,3,'FD');
  doc.setFillColor(79,110,247);doc.rect(ML,y,4,22,'F');
  doc.setTextColor(12,18,48);doc.setFontSize(17);doc.setFont('helvetica','bold');
  doc.text(tcN(muni),ML+9,y+13);
  doc.setTextColor(79,110,247);doc.setFontSize(8.5);doc.setFont('helvetica','normal');
  doc.text('Estado do Piauí',PW-MR,y+9,{align:'right'});
  doc.setFontSize(8);doc.setTextColor(100,110,140);
  doc.text('Eleições Gerais de 2022',PW-MR,y+16,{align:'right'});
  y+=28;

  // Build data per cargo
  const summaryData=CARGOS.map(cargo=>{
    const d=DATA.cargos[cargo];
    const ranked=d.ranking.map(([n])=>({n,v:(d.by_municipio[n]||{})[muni]||0})).filter(x=>x.v>0).sort((a,b)=>b.v-a.v);
    const total=ranked.reduce((s,x)=>s+x.v,0);
    return{cargo,ranked,total};
  }).filter(s=>s.total>0);

  // ── Summary KPI bar ──
  if(summaryData.length>0){
    const kpiW=(CW-(summaryData.length-1)*3)/summaryData.length;
    summaryData.forEach((s,i)=>{
      const [R,G,B]=CRGB[s.cargo];
      const kx=ML+i*(kpiW+3);
      doc.setFillColor(R,G,B);doc.roundedRect(kx,y,kpiW,18,2,2,'F');
      doc.setTextColor(255,255,255);
      doc.setFontSize(7);doc.setFont('helvetica','bold');
      doc.text(CLABEL[s.cargo],kx+kpiW/2,y+6,{align:'center',maxWidth:kpiW-4});
      doc.setFontSize(11);
      doc.text(fmtN(s.total),kx+kpiW/2,y+13,{align:'center'});
      doc.setFontSize(6.5);doc.setFont('helvetica','normal');
      doc.text(`${s.ranked.length} candidatos`,kx+kpiW/2,y+17.5,{align:'center'});
    });
    y+=24;
  }

  // ── Per-cargo detailed sections ──
  summaryData.forEach(({cargo,ranked,total},ci)=>{
    const [R,G,B]=CRGB[cargo];
    if(ci>0&&y>205){doc.addPage();y=20;}

    // Section header
    doc.setFillColor(R,G,B);doc.roundedRect(ML,y,CW,10,2,2,'F');
    doc.setTextColor(255,255,255);doc.setFontSize(9);doc.setFont('helvetica','bold');
    doc.text(`${CLABEL[cargo]}  ·  ${fmtN(total)} votos  ·  ${ranked.length} candidatos`,ML+5,y+6.5);
    y+=12;

    // Top 3 highlight boxes
    const top3=ranked.slice(0,Math.min(3,ranked.length));
    const BCOLORS=[[255,215,0],[192,192,192],[205,127,50]];
    const BLABELS=['1º Lugar','2º Lugar','3º Lugar'];
    const bW=(CW-(top3.length-1)*3)/top3.length;
    top3.forEach((item,i)=>{
      const bx=ML+i*(bW+3);
      const [br,bg,bb]=BCOLORS[i];
      doc.setFillColor(br,bg,bb);doc.setDrawColor(175,175,175);doc.setLineWidth(0.2);
      doc.roundedRect(bx,y,bW,19,2,2,'FD');
      doc.setTextColor(25,25,25);
      doc.setFontSize(6.5);doc.setFont('helvetica','bold');
      doc.text(BLABELS[i],bx+5,y+5.5);
      doc.setFontSize(8);
      doc.text(truncN(tcN(item.n),Math.floor(bW/2.1)),bx+5,y+11);
      doc.setFontSize(10);
      doc.text(fmtN(item.v),bx+bW-4,y+17,{align:'right'});
      doc.setFontSize(6.5);doc.setFont('helvetica','normal');doc.setTextColor(50,50,50);
      doc.text(pctN(item.v,total),bx+5,y+17);
    });
    y+=23;

    // Full ranking table
    const rows=ranked.map((item,idx)=>[String(idx+1),tcN(item.n),fmtN(item.v),pctN(item.v,total)]);
    doc.autoTable({
      head:[['#','Candidato','Votos','% do Total']],
      body:rows,
      startY:y,
      styles:{fontSize:8,cellPadding:{top:2.5,bottom:2.5,left:3.5,right:3.5},font:'helvetica',textColor:[18,26,54]},
      headStyles:{fillColor:[R,G,B],textColor:[255,255,255],fontStyle:'bold',fontSize:8},
      alternateRowStyles:{fillColor:[245,248,255]},
      columnStyles:{0:{halign:'center',cellWidth:9},1:{cellWidth:110},2:{halign:'right',cellWidth:30},3:{halign:'right',cellWidth:27}},
      margin:{left:ML,right:MR},
      theme:'grid',
      didDrawPage:data=>{
        if(data.pageNumber>1){
          doc.setFillColor(20,24,40);doc.rect(0,0,PW,10,'F');
          doc.setFillColor(R,G,B);doc.rect(0,0,4,10,'F');
          doc.setTextColor(255,255,255);doc.setFontSize(7.5);doc.setFont('helvetica','bold');
          doc.text(`${tcN(muni)} — ${CLABEL[cargo]}`,ML+4,6.5);
          doc.text('Dashboard Eleitoral Piauí 2022',PW-MR,6.5,{align:'right'});
        }
      }
    });
    y=doc.lastAutoTable.finalY+12;
  });

  // ── Footer ──
  const pageCount=doc.internal.getNumberOfPages();
  for(let i=1;i<=pageCount;i++){
    doc.setPage(i);
    doc.setDrawColor(195,200,225);doc.setLineWidth(0.3);doc.line(ML,PH-8,PW-MR,PH-8);
    doc.setFontSize(7);doc.setFont('helvetica','normal');doc.setTextColor(150,158,185);
    doc.text(`Pág. ${i} de ${pageCount}`,ML,PH-4.5);
    doc.text('Dashboard Eleitoral Piauí 2022  ·  Fonte: Tribunal Superior Eleitoral (TSE)',PW/2,PH-4.5,{align:'center'});
    doc.text(now,PW-MR,PH-4.5,{align:'right'});
  }
  doc.save(`municipio_${muni.replace(/[^A-Z0-9]/gi,'_')}.pdf`);
}

// ─── MAPA DE ZONAS ELEITORAIS ───
let _zmap=null,_zmap_layer=null,_zmap_cache=null,_zmap_colors=null;
let _zmap_muni_zone={};  // muni -> zona_str (primary zone)
let _zmap_cur_cargo='DEPUTADO ESTADUAL';
let _zmap_cur_zona=null;
let _zmap_mode='zona';         // 'zona' | 'candidato'
let _zmap_cand_filter='mais';  // 'mais' | 'menos'

function _zmapBuildCache(){
  if(_zmap_cache)return;
  _zmap_cache={};
  _zmap_muni_zone={};
  for(const[muni,zones] of Object.entries(SECTIONS.sec)){
    for(const[zona_str,secs] of Object.entries(zones)){
      if(!_zmap_cache[zona_str]){
        _zmap_cache[zona_str]={munis:[],sec_count:0,cand_votes:[{},{},{},{}],sections:[]};
      }
      const zd=_zmap_cache[zona_str];
      if(!zd.munis.includes(muni))zd.munis.push(muni);
      if(!_zmap_muni_zone[muni])_zmap_muni_zone[muni]=zona_str;
      for(const[sec_str,sec_data] of Object.entries(secs)){
        zd.sec_count++;
        zd.sections.push({sec:parseInt(sec_str),muni,d:sec_data});
        for(let ci=0;ci<4;ci++){
          const cv=sec_data[3][ci]||{};
          for(const[cid,v] of Object.entries(cv)){
            zd.cand_votes[ci][cid]=(zd.cand_votes[ci][cid]||0)+v;
          }
        }
      }
    }
  }
  // Build color palette — golden angle for max visual distinction
  const sortedZones=Object.keys(_zmap_cache).sort((a,b)=>parseInt(a)-parseInt(b));
  _zmap_colors={};
  sortedZones.forEach((z,i)=>{
    const hue=Math.round((i*137.508)%360);
    const sat=52+(i%4)*5;
    const lit=42+(i%6)*2;
    _zmap_colors[z]=`hsl(${hue},${sat}%,${lit}%)`;
  });
}

function initZoneMap(){
  _zmapBuildCache();
  if(_zmap)return;
  _zmap=L.map('zmap-leaflet',{zoomControl:true}).setView([-7.7,-42.7],6);
  L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
    {attribution:'©OpenStreetMap ©CartoDB',maxZoom:14}).addTo(_zmap);
  _zmapPopulateCands();
  _zmapRenderLayer();
  _zmapBuildLegend();
  _zmapUpdateStats();
}

function _zmapRenderLayer(){
  if(_zmap_layer){_zmap_layer.remove();_zmap_layer=null;}
  const cargo=_zmap_cur_cargo;
  const ci=SDRLL_CARGOS.indexOf(cargo);

  _zmap_layer=L.geoJSON(PIMAP_GEO,{
    style:feat=>{
      const tse=feat.properties.tse;
      const zona=tse?_zmap_muni_zone[tse]:null;
      return{fillColor:zona?_zmap_colors[zona]:'#1a1d27',fillOpacity:zona?0.72:0.25,color:'#0d1020',weight:0.8};
    },
    onEachFeature:(feat,layer)=>{
      const tse=feat.properties.tse;
      const zona=tse?_zmap_muni_zone[tse]:null;
      layer.on({
        mouseover:e=>{
          e.target.setStyle({fillOpacity:0.93,weight:2,color:'#fff'});
          const zd=zona?_zmap_cache[zona]:null;
          const totalV=zd?Object.values(zd.cand_votes[ci]).reduce((s,v)=>s+v,0):0;
          let leadName='—';
          if(zd){
            let maxV=0,leadIdx=-1;
            for(const[cid,v] of Object.entries(zd.cand_votes[ci])){if(v>maxV){maxV=v;leadIdx=parseInt(cid);}}
            if(leadIdx>=0)leadName=tc(DATA.cargos[cargo].ranking[leadIdx]?.[0]||'').split(' ').slice(0,2).join(' ');
          }
          L.popup({className:'map-tooltip',closeButton:false,offset:[0,-4]})
            .setLatLng(e.latlng)
            .setContent(`<b>${tse?tc(tse):'—'}</b><br><span style="color:#94a3b8">Zona ${zona||'—'}${zd?' · '+zd.munis.length+' mun.':''}</span><br>${fmt(totalV)} votos<br>👑 ${leadName}`)
            .openOn(_zmap);
        },
        mouseout:e=>{_zmap_layer.resetStyle(e.target);_zmap.closePopup();},
        click:()=>{if(zona)_zmapShowDrill(zona);}
      });
    }
  }).addTo(_zmap);
}

function zmapSetMode(mode){
  _zmap_mode=mode;
  document.getElementById('zmap-mode-btn-zona').classList.toggle('active',mode==='zona');
  document.getElementById('zmap-mode-btn-cand').classList.toggle('active',mode==='candidato');
  const wrap=document.getElementById('zmap-cand-wrap');
  if(mode==='candidato'){
    wrap.classList.remove('hidden'); wrap.style.display='flex';
    zmapRenderCandLayer();
  } else {
    wrap.classList.add('hidden');
    _zmapRenderLayer();
    _zmapBuildLegend();
    _zmapUpdateStats();
  }
}

function zmapSetCandFilter(filter){
  _zmap_cand_filter=filter;
  document.getElementById('zmap-filter-mais').classList.toggle('active',filter==='mais');
  document.getElementById('zmap-filter-menos').classList.toggle('active',filter==='menos');
  zmapRenderCandLayer();
}

function _zmapPopulateCands(){
  const cargo=_zmap_cur_cargo;
  const sel=document.getElementById('zmap-cand-sel');
  sel.innerHTML=DATA.cargos[cargo].ranking.map(([n])=>
    `<option value="${n}">${tc(n)}</option>`).join('');
}

function _zmapHexToRgb(hex){
  const r=parseInt(hex.slice(1,3),16);
  const g=parseInt(hex.slice(3,5),16);
  const b=parseInt(hex.slice(5,7),16);
  return[r,g,b];
}

function _zmapLerp(t,fromRgb,toRgb){
  const r=Math.round(fromRgb[0]+(toRgb[0]-fromRgb[0])*t);
  const g=Math.round(fromRgb[1]+(toRgb[1]-fromRgb[1])*t);
  const b=Math.round(fromRgb[2]+(toRgb[2]-fromRgb[2])*t);
  return`rgb(${r},${g},${b})`;
}

function zmapRenderCandLayer(){
  if(!_zmap||!_zmap_layer)return;
  const cargo=_zmap_cur_cargo;
  const cand=document.getElementById('zmap-cand-sel').value;
  if(!cand)return;
  const filter=_zmap_cand_filter;
  const color=CARGO_COLORS[cargo];
  const bm=DATA.cargos[cargo].by_municipio[cand]||{};

  // Build vote map for all municipalities
  const muniVotes={};
  DATA.municipios.forEach(m=>{muniVotes[m]=bm[m]||0;});
  const allVals=Object.values(muniVotes);
  const withVotes=allVals.filter(v=>v>0);
  const maxV=withVotes.length?Math.max(...withVotes):1;
  const minV=withVotes.length?Math.min(...withVotes):0;
  const totalV=withVotes.reduce((s,v)=>s+v,0);

  const darkRgb=_zmapHexToRgb('#1a1d27');
  const accentRgb=_zmapHexToRgb(color);
  // Thresholds for "menos" mode
  const t10=maxV*0.05, t25=maxV*0.15;

  _zmap_layer.eachLayer(layer=>{
    const tse=layer.feature?.properties?.tse;
    if(!tse){return;}
    const v=muniVotes[tse]??0;
    let fillColor,fillOpacity;

    if(filter==='mais'){
      if(v===0){fillColor='#1a1d27';fillOpacity=0.25;}
      else{
        const t=Math.sqrt((v-minV)/Math.max(maxV-minV,1));
        fillColor=_zmapLerp(t,darkRgb,accentRgb);
        fillOpacity=0.25+t*0.65;
      }
    } else {
      // menos: highlight where candidate is weak (red→orange→yellow = weak)
      if(v===0){fillColor='#f74f6e';fillOpacity=0.82;}
      else if(v<=t10){fillColor='#f7934f';fillOpacity=0.75;}
      else if(v<=t25){fillColor='#fbbf24';fillOpacity=0.68;}
      else{
        const t=v/maxV;
        fillColor=_zmapLerp(t*0.6,darkRgb,accentRgb);
        fillOpacity=0.18+t*0.25;
      }
    }
    layer.setStyle({fillColor,fillOpacity,color:'#0d1020',weight:0.8});
  });

  // Update pill
  document.getElementById('zmap-stat-votes').textContent=
    `${fmt(totalV)} votos · ${withVotes.length} mun.`;

  // Rebuild legend for this mode
  const leg=document.getElementById('zmap-legend');
  if(filter==='mais'){
    leg.innerHTML=`<div style="display:flex;align-items:center;gap:8px;font-size:0.75rem;color:var(--text-muted)">
      <span>Sem votos</span>
      <div style="width:130px;height:10px;border-radius:5px;background:linear-gradient(to right,#1a1d27,${color});border:1px solid rgba(255,255,255,0.1)"></div>
      <span>Mais votos</span>
    </div>`;
  } else {
    leg.innerHTML=`<div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:0.75rem;color:var(--text-muted)">
      <div class="map-legend-item"><div class="map-leg-swatch" style="background:#f74f6e"></div><span>Sem votos</span></div>
      <div class="map-legend-item"><div class="map-leg-swatch" style="background:#f7934f"></div><span>&lt;5% do máx.</span></div>
      <div class="map-legend-item"><div class="map-leg-swatch" style="background:#fbbf24"></div><span>&lt;15% do máx.</span></div>
      <div class="map-legend-item"><div class="map-leg-swatch" style="background:${color}40"></div><span>Bom desempenho</span></div>
    </div>`;
  }
}

function zmapChangeCargo(cargo){
  _zmap_cur_cargo=cargo;
  document.querySelectorAll('#zmap-cargo-tabs .map-tab').forEach(b=>b.classList.toggle('active',b.dataset.cargo===cargo));
  _zmapPopulateCands();
  if(_zmap_mode==='candidato'){
    zmapRenderCandLayer();
  } else {
    _zmapBuildLegend();
    _zmapUpdateStats();
  }
  if(_zmap_cur_zona)_zmapShowDrill(_zmap_cur_zona);
}

function _zmapShowDrill(zona){
  _zmap_cur_zona=zona;
  const cargo=_zmap_cur_cargo;
  const ci=SDRLL_CARGOS.indexOf(cargo);
  const color=CARGO_COLORS[cargo];
  const zd=_zmap_cache[zona];
  if(!zd)return;

  const sortedCands=Object.entries(zd.cand_votes[ci])
    .map(([cid,v])=>({cid:parseInt(cid),v,name:DATA.cargos[cargo].ranking[parseInt(cid)]?.[0]||''}))
    .filter(e=>e.name&&e.v>0).sort((a,b)=>b.v-a.v);
  const totalV=sortedCands.reduce((s,e)=>s+e.v,0);
  const most=sortedCands[0];
  const least=sortedCands[sortedCands.length-1];
  const maxV=most?.v||1;

  const topBars=sortedCands.slice(0,8).map((c,i)=>{
    const w=(c.v/maxV*100).toFixed(0);
    const medal=['🥇','🥈','🥉'][i]||'';
    return`<div style="display:flex;align-items:center;gap:6px;padding:3.5px 0;font-size:0.77rem">
      <span style="width:16px;text-align:center;flex-shrink:0">${medal||`<span style="color:var(--text-muted);font-size:0.69rem">${i+1}</span>`}</span>
      <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${c.name}">${tc(sh(c.name,22))}</span>
      <div style="width:44px;background:rgba(255,255,255,0.05);border-radius:2px;height:4px;flex-shrink:0"><div style="width:${w}%;height:4px;border-radius:2px;background:${color}"></div></div>
      <span style="font-weight:700;width:46px;text-align:right;flex-shrink:0">${fmt(c.v)}</span>
    </div>`;
  }).join('');

  const secsSorted=[...zd.sections].sort((a,b)=>a.sec-b.sec||a.muni.localeCompare(b.muni));
  const secCards=secsSorted.map(({sec,muni,d})=>{
    const[nr_local,nm_idx,end_idx,cargo_arr]=d;
    const nm_local=SECTIONS.locs[nm_idx]||'—';
    const address=SECTIONS.ends[end_idx]||'—';
    const cv=cargo_arr[ci]||{};
    const secEntries=Object.entries(cv)
      .map(([cid,v])=>({cid:parseInt(cid),v,name:DATA.cargos[cargo].ranking[parseInt(cid)]?.[0]||''}))
      .filter(e=>e.name&&e.v>0).sort((a,b)=>b.v-a.v);
    const secTotal=secEntries.reduce((s,e)=>s+e.v,0);
    const sMost=secEntries[0];
    const sLeast=secEntries[secEntries.length-1];
    const mapsUrl=`https://maps.google.com/?q=${encodeURIComponent(address+', '+tc(muni)+', Piauí, Brasil')}`;
    return`<div style="background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:10px;margin-bottom:6px">
      <div style="display:flex;align-items:center;gap:6px;margin-bottom:3px">
        <span style="font-size:0.69rem;font-weight:700;color:var(--accent);background:rgba(79,110,247,0.12);border-radius:3px;padding:1px 6px;flex-shrink:0">Seção ${sec}</span>
        <span style="font-size:0.75rem;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${nm_local}">${tc(nm_local)}</span>
      </div>
      <div style="font-size:0.68rem;color:var(--text-muted);margin-bottom:5px">
        <a href="${mapsUrl}" target="_blank" rel="noopener" style="color:var(--text-muted);text-decoration:none" title="Abrir no Google Maps">📍 ${sh(address,34)}<span style="color:var(--accent);font-size:0.6rem;margin-left:3px;font-weight:700">↗</span></a>
      </div>
      <div style="font-size:0.67rem;color:var(--text-muted);margin-bottom:5px">${tc(muni)}</div>
      ${sMost?`<div style="display:flex;align-items:center;gap:5px;font-size:0.72rem;padding:2px 0">
        <span style="background:rgba(253,215,0,0.15);color:var(--gold);font-size:0.6rem;font-weight:700;padding:1px 5px;border-radius:3px;flex-shrink:0">★ Mais</span>
        <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${sMost.name}">${tc(sh(sMost.name,18))}</span>
        <b style="flex-shrink:0">${fmt(sMost.v)}</b>
        <span style="color:var(--text-muted);font-size:0.67rem;flex-shrink:0">${pct(sMost.v,secTotal)}</span>
      </div>`:''}
      ${sLeast&&sLeast.cid!==sMost?.cid?`<div style="display:flex;align-items:center;gap:5px;font-size:0.72rem;padding:2px 0">
        <span style="background:rgba(247,79,110,0.15);color:var(--accent4);font-size:0.6rem;font-weight:700;padding:1px 5px;border-radius:3px;flex-shrink:0">▼ Menos</span>
        <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${sLeast.name}">${tc(sh(sLeast.name,18))}</span>
        <b style="flex-shrink:0">${fmt(sLeast.v)}</b>
        <span style="color:var(--text-muted);font-size:0.67rem;flex-shrink:0">${pct(sLeast.v,secTotal)}</span>
      </div>`:''}
      <div style="font-size:0.65rem;color:var(--text-muted);margin-top:4px;text-align:right">${secEntries.length} candidatos · ${fmt(secTotal)} votos</div>
    </div>`;
  }).join('');

  document.getElementById('zmap-no-drill').classList.add('hidden');
  const content=document.getElementById('zmap-drill-content');
  content.classList.remove('hidden');
  content.innerHTML=`
    <button class="map-drill-close" onclick="zmapCloseDrill()" style="float:right;margin-bottom:4px">✕</button>
    <div style="font-size:1.05rem;font-weight:700;margin-bottom:2px;padding-top:2px">Zona ${zona}</div>
    <div style="font-size:0.75rem;color:var(--text-muted);margin-bottom:10px">
      ${zd.munis.length} municípios · ${zd.sec_count} seções · ${fmt(totalV)} votos
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:12px;padding-bottom:10px;border-bottom:1px solid var(--border)">
      ${zd.munis.sort().map(m=>`<span style="background:rgba(79,110,247,0.1);border:1px solid rgba(79,110,247,0.2);border-radius:4px;padding:2px 7px;font-size:0.72rem">${tc(m)}</span>`).join('')}
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:12px">
      <div style="background:rgba(253,215,0,0.07);border:1px solid rgba(253,215,0,0.22);border-radius:8px;padding:9px">
        <div style="font-size:0.62rem;font-weight:700;text-transform:uppercase;color:var(--gold);margin-bottom:4px">★ Mais votado</div>
        <div style="font-size:0.77rem;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${most?most.name:''}">${most?tc(sh(most.name,16)):'—'}</div>
        <div style="font-size:1rem;font-weight:800;color:var(--gold);margin-top:2px">${most?fmt(most.v):'—'}</div>
        <div style="font-size:0.67rem;color:var(--text-muted)">${most?pct(most.v,totalV):''}</div>
      </div>
      <div style="background:rgba(247,79,110,0.07);border:1px solid rgba(247,79,110,0.22);border-radius:8px;padding:9px">
        <div style="font-size:0.62rem;font-weight:700;text-transform:uppercase;color:var(--accent4);margin-bottom:4px">▼ Menos votado</div>
        <div style="font-size:0.77rem;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${least?least.name:''}">${least?tc(sh(least.name,16)):'—'}</div>
        <div style="font-size:1rem;font-weight:800;color:var(--accent4);margin-top:2px">${least?fmt(least.v):'—'}</div>
        <div style="font-size:0.67rem;color:var(--text-muted)">${least?pct(least.v,totalV):''}</div>
      </div>
    </div>
    <div style="font-size:0.7rem;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin-bottom:7px">Top Candidatos — ${cargo}</div>
    ${topBars}
    <div style="font-size:0.7rem;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:var(--text-muted);margin:13px 0 8px;padding-top:10px;border-top:1px solid var(--border)">
      Seções (${zd.sec_count})
    </div>
    <div style="max-height:380px;overflow-y:auto;padding-right:3px" class="scroll">${secCards}</div>`;
}

function zmapCloseDrill(){
  _zmap_cur_zona=null;
  document.getElementById('zmap-no-drill').classList.remove('hidden');
  document.getElementById('zmap-drill-content').classList.add('hidden');
}

function _zmapBuildLegend(){
  if(!_zmap_cache)return;
  const cargo=_zmap_cur_cargo;
  const ci=SDRLL_CARGOS.indexOf(cargo);
  const sortedZones=Object.keys(_zmap_cache).sort((a,b)=>parseInt(a)-parseInt(b));
  document.getElementById('zmap-legend').innerHTML=sortedZones.map(z=>{
    const tv=Object.values(_zmap_cache[z].cand_votes[ci]).reduce((s,v)=>s+v,0);
    return`<div class="map-legend-item" style="cursor:pointer" onclick="_zmapShowDrill('${z}')" title="Zona ${z} · ${fmt(tv)} votos · ${_zmap_cache[z].sec_count} seções">
      <div class="map-leg-swatch" style="background:${_zmap_colors[z]}"></div>
      <span>Z.${z}</span>
    </div>`;
  }).join('');
}

function _zmapUpdateStats(){
  if(!_zmap_cache)return;
  const ci=SDRLL_CARGOS.indexOf(_zmap_cur_cargo);
  const totalZones=Object.keys(_zmap_cache).length;
  let totalSecs=0,totalVotes=0;
  for(const zd of Object.values(_zmap_cache)){
    totalSecs+=zd.sec_count;
    totalVotes+=Object.values(zd.cand_votes[ci]).reduce((s,v)=>s+v,0);
  }
  document.getElementById('zmap-stat-zones').textContent=`${totalZones} zonas`;
  document.getElementById('zmap-stat-secs').textContent=`${fmt(totalSecs)} seções`;
  document.getElementById('zmap-stat-votes').textContent=`${fmt(totalVotes)} votos (${CARGO_ICONS[_zmap_cur_cargo]})`;
}

// ─── DRILL-DOWN POR SEÇÃO ───
let _sdrll={muni:null,zona:null};

function sdrllInit(){
  const ms=document.getElementById('sdrll-muni');
  DATA.municipios.sort().forEach(m=>{const o=document.createElement('option');o.value=m;o.textContent=tc(m);ms.appendChild(o);});
  sdrllChangeCargo();
}

function sdrllChangeCargo(){
  const cargo=document.getElementById('sdrll-cargo').value;
  const sel=document.getElementById('sdrll-cand');
  sel.innerHTML='<option value="">-- Todos os candidatos --</option>'+
    DATA.cargos[cargo].ranking.map(([n])=>`<option value="${n}">${tc(n)}</option>`).join('');
  sdrllRefresh();
}

function sdrllRefresh(){
  if(_sdrll.zona!==null) sdrllRenderSecoes(_sdrll.zona);
  else if(_sdrll.muni) sdrllRenderZonas();
}

function sdrllSelectMuni(){
  _sdrll={muni:document.getElementById('sdrll-muni').value,zona:null};
  document.getElementById('sdrll-secao-view').classList.add('hidden');
  document.getElementById('sdrll-zona-view').classList.add('hidden');
  if(!_sdrll.muni){
    document.getElementById('sdrll-placeholder').classList.remove('hidden');
    document.getElementById('sdrll-breadcrumb').classList.add('hidden');
    return;
  }
  document.getElementById('sdrll-placeholder').classList.add('hidden');
  sdrllRenderZonas();
}

function sdrllBreadcrumb(extra){
  const bc=document.getElementById('sdrll-breadcrumb');
  bc.classList.remove('hidden');
  bc.innerHTML=`<span class="sdrll-bc-back" onclick="sdrllSelectMuni()">${tc(_sdrll.muni)}</span>`+
    (extra?`<span class="sdrll-bc-sep">›</span>${extra}`:'');
}

function sdrllRenderZonas(){
  const cargo=document.getElementById('sdrll-cargo').value;
  const cand=document.getElementById('sdrll-cand').value;
  const ci=SDRLL_CARGOS.indexOf(cargo);
  const color=CARGO_COLORS[cargo];
  _sdrll.zona=null;

  const muniData=SECTIONS.sec[_sdrll.muni];
  if(!muniData){
    document.getElementById('sdrll-zona-view').innerHTML='<div style="color:var(--text-muted);padding:20px">Sem dados de seção para este município.</div>';
    document.getElementById('sdrll-zona-view').classList.remove('hidden');
    sdrllBreadcrumb('');
    return;
  }

  sdrllBreadcrumb(`<span class="sdrll-bc-active">Zonas</span>`);

  const zonas=Object.keys(muniData).map(Number).sort((a,b)=>a-b);
  let candIdx=-1;
  if(cand) candIdx=DATA.cargos[cargo].ranking.findIndex(([n])=>n===cand);

  let html=`<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:12px;margin-top:4px;">`;
  for(const zona of zonas){
    const secMap=muniData[zona];
    const secs=Object.values(secMap);
    const nSec=secs.length;
    let totalV=0; const cmap={};
    for(const sec of secs){
      const cv=sec[3][ci]||{};
      for(const[cid,v] of Object.entries(cv)){totalV+=v;cmap[cid]=(cmap[cid]||0)+v;}
    }
    let leadIdx=-1,leadV=0;
    for(const[cid,v] of Object.entries(cmap)){if(v>leadV){leadV=v;leadIdx=parseInt(cid);}}
    const leadName=leadIdx>=0?DATA.cargos[cargo].ranking[leadIdx]?.[0]:'';
    const myV=candIdx>=0?(cmap[candIdx]||0):0;
    const myPct=totalV>0?(myV/totalV*100).toFixed(1):0;

    html+=`<div class="sdrll-zcard" onclick="sdrllRenderSecoes(${zona})">
      <div class="sdrll-zcard-header">Zona ${zona}</div>
      <div class="sdrll-zcard-stat"><span>${nSec} seções</span><span class="lbl">seções</span></div>
      <div class="sdrll-zcard-stat"><b>${fmt(totalV)}</b><span class="lbl">votos</span></div>
      <div class="sdrll-zcard-leader">👑 ${leadName?tc(sh(leadName,22)):'—'}</div>
      ${candIdx>=0?`<div class="sdrll-zcard-cand">🔍 ${fmt(myV)} votos (${myPct}%)</div>`:''}
    </div>`;
  }
  html+='</div>';

  const view=document.getElementById('sdrll-zona-view');
  view.innerHTML=html; view.classList.remove('hidden');
  document.getElementById('sdrll-secao-view').classList.add('hidden');
}

function sdrllRenderSecoes(zona){
  _sdrll.zona=zona;
  const cargo=document.getElementById('sdrll-cargo').value;
  const cand=document.getElementById('sdrll-cand').value;
  const ci=SDRLL_CARGOS.indexOf(cargo);
  const color=CARGO_COLORS[cargo];

  const zonaData=SECTIONS.sec[_sdrll.muni]?.[zona];
  if(!zonaData) return;

  sdrllBreadcrumb(`<span class="sdrll-bc-back" onclick="sdrllRenderZonas()">Zonas</span><span class="sdrll-bc-sep">›</span><span class="sdrll-bc-active">Zona ${zona}</span>`);

  const secoes=Object.entries(zonaData).map(([s,d])=>[parseInt(s),d]).sort((a,b)=>a[0]-b[0]);

  // Zone summary
  let zTotal=0; const locSet=new Set(); const zCmap={};
  let candIdx=-1;
  if(cand) candIdx=DATA.cargos[cargo].ranking.findIndex(([n])=>n===cand);
  for(const[,sec] of secoes){
    locSet.add(sec[1]);
    const cv=sec[3][ci]||{};
    for(const[cid,v] of Object.entries(cv)){zTotal+=v;zCmap[cid]=(zCmap[cid]||0)+v;}
  }
  const myZTotal=candIdx>=0?(zCmap[candIdx]||0):0;
  const myZPct=zTotal>0?(myZTotal/zTotal*100).toFixed(1):0;
  const myZPos=candIdx>=0?Object.entries(zCmap).sort((a,b)=>b[1]-a[1]).findIndex(([i])=>parseInt(i)===candIdx)+1:0;

  let html=`<div class="sdrll-zone-summary">
    <div class="sdrll-zstat"><b>${secoes.length}</b><span>Seções</span></div>
    <div class="sdrll-zstat"><b>${locSet.size}</b><span>Locais</span></div>
    <div class="sdrll-zstat"><b>${fmt(zTotal)}</b><span>Votos (${CARGO_ICONS[cargo]})</span></div>
    ${candIdx>=0?`<div class="sdrll-zstat" style="border-left:2px solid ${color}"><b>${fmt(myZTotal)}</b><span>${tc(cand.split(' ')[0])} · ${myZPct}% · ${myZPos>0?myZPos+'º':'—'}</span></div>`:''}
  </div>
  <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:10px;">`;

  for(const[sec,secData] of secoes){
    const[nr_local,nm_idx,end_idx,cargo_arr]=secData;
    const nm_local=SECTIONS.locs[nm_idx]||'—';
    const address=SECTIONS.ends[end_idx]||'—';
    const cv=cargo_arr[ci]||{};

    // Sort all candidates by votes
    const entries=Object.entries(cv)
      .map(([cid,v])=>({idx:parseInt(cid),v,name:DATA.cargos[cargo].ranking[parseInt(cid)]?.[0]||''}))
      .filter(e=>e.name&&e.v>0)
      .sort((a,b)=>b.v-a.v);

    const totalSec=entries.reduce((s,e)=>s+e.v,0);
    const mostVoted=entries[0];
    const leastVoted=entries[entries.length-1];
    const myEntry=candIdx>=0?entries.find(e=>e.idx===candIdx):null;
    const myPos=myEntry?entries.indexOf(myEntry)+1:0;

    // Mini bar — top 5 candidates
    const top5=entries.slice(0,5);
    const maxV=top5[0]?.v||1;
    const miniBar=top5.map(e=>{
      const isMe=myEntry&&e.idx===myEntry.idx;
      const isMost=e.idx===mostVoted?.idx;
      const w=(e.v/maxV*100).toFixed(0);
      const barClr=isMe?color:(isMost?'var(--gold)':'var(--surface)');
      const barBg=isMe?color+'40':(isMost?'rgba(253,215,0,0.12)':'rgba(255,255,255,0.05)');
      return `<div class="sdrll-mini-row" style="${isMe?'background:'+color+'10;border-radius:4px;padding:1px 3px;margin:0 -3px':''}">
        <div style="width:72px;background:rgba(255,255,255,0.05);border-radius:2px;height:5px;flex-shrink:0">
          <div style="width:${w}%;height:5px;border-radius:2px;background:${isMe?color:(isMost?'var(--gold)':'var(--accent)')}"></div>
        </div>
        <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin-left:4px;${isMe?'color:'+color+';font-weight:700':'color:var(--text-muted)'}">${tc(sh(e.name,22))}</span>
        <b style="font-size:0.73rem;min-width:26px;text-align:right;${isMe?'color:'+color:''}">${fmt(e.v)}</b>
      </div>`;
    }).join('');

    html+=`<div class="sdrll-sec-card">
      <div class="sdrll-sec-header">
        <span class="sdrll-sec-num">Seção ${sec}</span>
        <span class="sdrll-sec-local" title="${nm_local}">${tc(nm_local)}</span>
      </div>
      <div class="sdrll-sec-addr"><a href="https://maps.google.com/?q=${encodeURIComponent(address+', '+tc(_sdrll.muni)+', Piauí, Brasil')}" target="_blank" rel="noopener" style="color:var(--text-muted);text-decoration:none;" title="Abrir no Google Maps">📍 ${address}<span style="font-size:0.65rem;color:var(--accent);margin-left:5px;font-weight:600">↗ Maps</span></a></div>
      <div class="sdrll-sec-summary">
        ${mostVoted?`<div class="sdrll-sec-row"><span class="sdrll-badge sdrll-gold">★ Mais votado</span><span class="sdrll-sec-name" title="${mostVoted.name}">${tc(sh(mostVoted.name,20))}</span><b>${fmt(mostVoted.v)}</b><span class="sdrll-sec-pct">${pct(mostVoted.v,totalSec)}</span></div>`:''}
        ${leastVoted&&leastVoted.idx!==mostVoted?.idx?`<div class="sdrll-sec-row"><span class="sdrll-badge sdrll-red">▼ Menos votado</span><span class="sdrll-sec-name" title="${leastVoted.name}">${tc(sh(leastVoted.name,20))}</span><b>${fmt(leastVoted.v)}</b><span class="sdrll-sec-pct">${pct(leastVoted.v,totalSec)}</span></div>`:''}
        ${myEntry?`<div class="sdrll-sec-row sdrll-my"><span class="sdrll-badge sdrll-blue">🔍 ${myPos}º lugar</span><span class="sdrll-sec-name" title="${myEntry.name}">${tc(sh(myEntry.name,20))}</span><b>${fmt(myEntry.v)}</b><span class="sdrll-sec-pct">${pct(myEntry.v,totalSec)}</span></div>`:''}
        ${!myEntry&&cand?`<div style="font-size:0.73rem;color:var(--text-muted);padding:3px 0">🔍 Candidato sem votos nesta seção</div>`:''}
      </div>
      <div class="sdrll-sec-divider"></div>
      ${miniBar}
      <div style="font-size:0.69rem;color:var(--text-muted);margin-top:5px">${entries.length} candidatos · ${fmt(totalSec)} votos · Local ${nr_local}</div>
    </div>`;
  }
  html+='</div>';

  const view=document.getElementById('sdrll-secao-view');
  view.innerHTML=html; view.classList.remove('hidden');
  document.getElementById('sdrll-zona-view').classList.add('hidden');
}

// ─── INIT ───
buildWinnerCards();
buildCargoPanels();
updateCmpCandidates();
initMuniSelect();
initMuniStatsSelect();
updateIcCandidates();
updateAiCandidates();
buildElectedSection();
initPartySection();
buildInsights();
initMapSection();
initZoneMap();
sdrllInit();
document.getElementById('map-cand-sel').addEventListener('change',renderMapLayer);
document.getElementById('zone-cargo').addEventListener('change',updateZoneCands);
document.getElementById('zone-cand').addEventListener('change',renderZoneChart);
updateZoneCands();
</script></body></html>""")

with open('c:/projetos/eleicao-2026-monitor/dashboard.html', 'w', encoding='utf-8') as f:
    f.writelines(html_parts)

size = os.path.getsize('c:/projetos/eleicao-2026-monitor/dashboard.html')
print(f'dashboard.html: {size:,} bytes = {size/1024:.0f} KB')
