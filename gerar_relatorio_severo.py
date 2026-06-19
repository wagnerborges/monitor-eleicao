#!/usr/bin/env python3
"""
Relatório Detalhado — Deputado Severo Maria Eulálio Neto
Eleições Gerais Estaduais do Piauí — 2022
"""

import json, io, os, math
from datetime import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec
import numpy as np

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image, HRFlowable, KeepTogether
)
from reportlab.platypus.flowables import Flowable
from reportlab.pdfgen import canvas as pdfcanvas

# ── Config ──
DATA_FILE  = 'c:/projetos/eleicao-2026-monitor/data.json'
OUTPUT     = 'c:/projetos/eleicao-2026-monitor/relatorio_severo.pdf'
SEVERO     = 'SEVERO MARIA EULALIO NETO'
GEORGIANO  = 'GEORGIANO FERNANDES LIMA NETO'
CARGO      = 'DEPUTADO ESTADUAL'
NOW        = datetime.now().strftime('%d/%m/%Y às %H:%M')
PW, PH     = A4  # 595.28 x 841.89 pt

# ── Palette ──
CS    = colors.HexColor('#f74f6e')   # Severo accent
CSL   = colors.HexColor('#fce7f3')
CG    = colors.HexColor('#4f6ef7')   # Georgiano accent
CGL   = colors.HexColor('#e0e7ff')
CGOLD = colors.HexColor('#f59e0b')
CSILV = colors.HexColor('#9ca3af')
CBRZ  = colors.HexColor('#b45309')
CGRN  = colors.HexColor('#10b981')
CGRNL = colors.HexColor('#d1fae5')
CRED  = colors.HexColor('#ef4444')
CREDL = colors.HexColor('#fee2e2')
CYEL  = colors.HexColor('#fbbf24')
CYELL = colors.HexColor('#fef3c7')
CBLUE = colors.HexColor('#3b82f6')
CBLUL = colors.HexColor('#dbeafe')
CDARK = colors.HexColor('#111827')
CGRAY = colors.HexColor('#6b7280')
CGRAY2= colors.HexColor('#94a3b8')
CBDR  = colors.HexColor('#e2e8f0')
CBG   = colors.HexColor('#f8fafc')
CBGD  = colors.HexColor('#f1f5f9')
CWHIT = colors.white

# ── Matplotlib RGB (0-1) ──
MS_CLR  = (0.97, 0.31, 0.43)
MG_CLR  = (0.31, 0.43, 0.97)
MGRN    = (0.06, 0.72, 0.51)
MYEL    = (0.98, 0.75, 0.15)
MGRAY   = (0.58, 0.60, 0.63)

plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'axes.spines.top': False,
    'axes.spines.right': False, 'axes.grid': True,
    'grid.alpha': 0.3, 'figure.dpi': 150,
})

def tc(s):
    """Title case for names."""
    stop = {'de','do','da','dos','das','e','em','no','na','nos','nas'}
    words = s.lower().split()
    return ' '.join(w.capitalize() if i==0 or w not in stop else w
                    for i, w in enumerate(words))

def fmt(n):
    return f'{int(n):,}'.replace(',', '.')

def pct(v, t):
    return f'{v/t*100:.1f}%' if t else '0%'

def chart_buf():
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', facecolor='white', dpi=150)
    plt.close()
    buf.seek(0)
    return buf

def rl_img(buf, width):
    img = Image(buf)
    img.drawWidth  = width
    img.drawHeight = width * img.imageHeight / img.imageWidth
    return img

# ═══════════════════════════════════════════════════════════════
# DATA LOADING & ANALYTICS
# ═══════════════════════════════════════════════════════════════
with open(DATA_FILE, encoding='utf-8') as f:
    DATA = json.load(f)

dep      = DATA['cargos'][CARGO]
ranking  = dep['ranking']           # [[name, votes], ...]
totals   = DATA['totals'][CARGO]
munis    = DATA['municipios']

bm_sev   = dep['by_municipio'].get(SEVERO, {})
bz_sev   = dep['by_zona'].get(SEVERO, {})
bm_geo   = dep['by_municipio'].get(GEORGIANO, {})

tot_sev  = sum(bm_sev.values())
tot_geo  = sum(bm_geo.values())
rank_sev = next(i for i,(n,v) in enumerate(ranking,1) if n==SEVERO)
rank_geo = next(i for i,(n,v) in enumerate(ranking,1) if n==GEORGIANO)
tot_valid= totals['validos']
n_cands  = len(ranking)

# Per-municipality analysis for SEVERO
muni_analysis = []
for muni in munis:
    my_v = bm_sev.get(muni, 0)
    all_ranked = sorted(
        [(n, (dep['by_municipio'].get(n) or {}).get(muni, 0))
         for n, _ in ranking],
        key=lambda x: -x[1]
    )
    all_ranked = [(n, v) for n, v in all_ranked if v > 0]
    total_muni = sum(v for _, v in all_ranked)
    if total_muni == 0:
        continue
    my_pos = next((i+1 for i,(n,v) in enumerate(all_ranked) if n==SEVERO), 0)
    leader_n, leader_v = all_ranked[0]
    rivals = [(n,v) for n,v in all_ranked if n != SEVERO]
    main_rival = rivals[0] if rivals else None
    deficit = (leader_v - my_v) if my_pos > 1 else 0
    deficit_pct = deficit / total_muni if total_muni else 0
    my_share = my_v / total_muni if total_muni else 0
    is_winner = my_pos == 1
    margin = (my_v - all_ranked[1][1]) if is_winner and len(all_ranked) > 1 else 0
    margin_pct = margin / total_muni if total_muni else 0
    muni_analysis.append({
        'muni': muni, 'my_v': my_v, 'my_pos': my_pos,
        'total': total_muni, 'leader': (leader_n, leader_v),
        'rivals': rivals[:3], 'main_rival': main_rival,
        'deficit': deficit, 'deficit_pct': deficit_pct,
        'my_share': my_share, 'is_winner': is_winner,
        'margin': margin, 'margin_pct': margin_pct,
        'all_ranked': all_ranked,
    })

muni_with_votes = [x for x in muni_analysis if x['my_v'] > 0]
muni_won        = [x for x in muni_analysis if x['is_winner']]
muni_lost       = [x for x in muni_analysis if not x['is_winner'] and x['my_v'] > 0]

# Insights
strongholds   = sorted([x for x in muni_won  if x['margin_pct'] >= 0.10 and x['my_v'] >= 10],
                         key=lambda x: -x['margin'])[:12]
opportunities = sorted([x for x in muni_lost if x['my_pos'] <= 3 and x['deficit_pct'] <= 0.30 and x['total'] >= 50],
                         key=lambda x: x['deficit_pct'])[:12]
weak_zones    = sorted([x for x in muni_with_votes if x['my_share'] < 0.05 and x['total'] >= 100],
                         key=lambda x: -x['total'])[:10]
untapped      = sorted([x for x in muni_analysis if x['my_v'] == 0 and x['total'] >= 200],
                         key=lambda x: -x['total'])[:10]

# Rivals map
rival_map = {}
for mx in muni_lost:
    for i, (rn, rv) in enumerate(mx['rivals'][:3]):
        if rn not in rival_map:
            rival_map[rn] = {'name': rn, 'munis': 0, 'total_votes': 0, 'victories': 0}
        rival_map[rn]['munis'] += 1
        rival_map[rn]['total_votes'] += rv
        if i == 0:
            rival_map[rn]['victories'] += 1
top_rivals = sorted(rival_map.values(), key=lambda x: -x['victories'])[:8]

# Rivals by municipality (close losses)
rivals_by_muni = sorted(
    [x for x in muni_lost if x['my_pos'] <= 2 and x['deficit_pct'] <= 0.25],
    key=lambda x: x['deficit_pct']
)[:12]

# Strategic recommendations (replicate dashboard logic)
recom_hot    = sorted([x for x in opportunities if x['my_pos'] == 2 and x['deficit_pct'] <= 0.15],
                       key=lambda x: x['deficit_pct'])[:6]
recom_med    = sorted([x for x in opportunities if x not in recom_hot],
                       key=lambda x: x['deficit_pct'])[:6]
recom_low    = [x for x in weak_zones if x not in recom_hot and x not in recom_med][:4] + untapped[:4]

# Geo comparison
geo_analysis = {}
for muni in munis:
    sev_v = bm_sev.get(muni, 0)
    geo_v = bm_geo.get(muni, 0)
    if sev_v == 0 and geo_v == 0:
        continue
    all_r = sorted([(n,(dep['by_municipio'].get(n) or {}).get(muni,0)) for n,_ in ranking],
                    key=lambda x:-x[1])
    total_muni = sum(v for _,v in all_r if v > 0)
    geo_analysis[muni] = {'sev': sev_v, 'geo': geo_v, 'total': total_muni}

sev_won_vs_geo = sorted([(m, d) for m, d in geo_analysis.items() if d['sev'] > d['geo']],
                          key=lambda x: -(x[1]['sev'] - x[1]['geo']))
geo_won_vs_sev = sorted([(m, d) for m, d in geo_analysis.items() if d['geo'] > d['sev']],
                          key=lambda x: -(x[1]['geo'] - x[1]['sev']))

# SWOT derivation
win_rate    = len(muni_won) / len(muni_with_votes) if muni_with_votes else 0
state_pct   = tot_sev / tot_valid if tot_valid else 0
presence_rt = len(muni_with_votes) / len(munis)
top5_votes  = sum(x['my_v'] for x in sorted(muni_with_votes, key=lambda x:-x['my_v'])[:5])
top5_conc   = top5_votes / tot_sev if tot_sev else 0
dominant_wins   = [x for x in muni_won if x['my_share'] > 0.5]
close_losses    = [x for x in muni_lost if x['my_pos'] == 2 and x['deficit_pct'] < 0.15]
low_presence    = [x for x in muni_with_votes if x['my_share'] < 0.05]
high_val_missed = [x for x in muni_lost if x['total'] > 1000 and x['my_share'] < 0.10]
rival_dominated = [x for x in muni_lost if x['my_pos'] > 3 and x['total'] > 500]

def swot_items():
    S, W, O, T = [], [], [], []
    S.append(f'2º lugar com {fmt(tot_sev)} votos ({state_pct*100:.2f}% dos votos válidos do estado).')
    S.append(f'Presença em {len(muni_with_votes)} de 224 municípios ({presence_rt*100:.0f}% do estado).')
    if dominant_wins:
        S.append(f'{len(dominant_wins)} municípios com dominância acima de 50% dos votos locais.')
    S.append(f'Taxa de vitória de {win_rate*100:.1f}% nos municípios onde obteve votos.')
    if muni_won:
        top_muni = max(muni_with_votes, key=lambda x:x['my_v'])
        S.append(f'Município âncora: {tc(top_muni["muni"])} com {fmt(top_muni["my_v"])} votos.')

    if low_presence:
        W.append(f'{len(low_presence)} municípios com presença abaixo de 5% dos votos locais.')
    zero_munis = len(munis) - len(muni_with_votes)
    if zero_munis:
        W.append(f'Ausência total de votos em {zero_munis} municípios do estado.')
    if top5_conc > 0.40:
        W.append(f'Alta concentração: {top5_conc*100:.0f}% dos votos vêm dos 5 principais municípios (risco de base frágil).')
    if rank_geo > 0:
        W.append(f'Distância de {fmt(tot_geo - tot_sev)} votos para o 1º colocado (Georgiano).')

    if close_losses:
        O.append(f'{len(close_losses)} municípios onde perdeu por menos de 15% dos votos totais — alta conversão potencial.')
    if untapped:
        O.append(f'{len(untapped)} municípios com eleitorado ativo e zero votos registrados — território inexplorado.')
    if high_val_missed:
        O.append(f'{len(high_val_missed)} municípios de alto volume (>1.000 votos) com penetração abaixo de 10%.')
    O.append('Redistribuição geográfica pode ampliar base sem comprometer redutos.')

    T.append(f'{tc(GEORGIANO)} lidera com {fmt(tot_geo)} votos — vantagem de {fmt(tot_geo-tot_sev)} sobre Severo.')
    if rival_dominated:
        T.append(f'{len(rival_dominated)} municípios onde Severo ficou abaixo do 3º lugar com eleitorado significativo.')
    T.append('Alta fragmentação de deputados estaduais dificulta crescimento sem redistribuição de aliados.')
    if top5_conc > 0.35:
        T.append('Concentração geográfica pode ser vulnerável a mudanças locais (ex.: candidatura regional forte).')

    return S, W, O, T

SWOT = swot_items()

# Sorted municipality list for tables
muni_sorted_sev = sorted(muni_with_votes, key=lambda x: -x['my_v'])

print(f'[OK] Analytics concluídos: {len(muni_with_votes)} municípios com votos, '
      f'{len(muni_won)} vencidos, {len(opportunities)} oportunidades')

# ═══════════════════════════════════════════════════════════════
# CHART GENERATORS
# ═══════════════════════════════════════════════════════════════

def chart_top_munis(n=18):
    """Horizontal bar chart: top N municipalities for Severo."""
    items = muni_sorted_sev[:n]
    labels = [tc(x['muni']) for x in items]
    values = [x['my_v'] for x in items]
    bar_clrs = [MS_CLR if x['is_winner'] else (*MS_CLR[:2], 0.55) for x in items]
    # Use tuple colors: winner=solid, loser=lighter
    bar_clrs2 = []
    for x in items:
        if x['is_winner']:
            bar_clrs2.append((0.97, 0.31, 0.43))
        else:
            bar_clrs2.append((0.97, 0.55, 0.65))

    fig, ax = plt.subplots(figsize=(10, 7))
    bars = ax.barh(range(len(labels)), values, color=bar_clrs2, edgecolor='white', linewidth=0.5, height=0.75)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel('Votos', fontsize=9)
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{int(v):,}'.replace(',','.')))
    ax.set_title(f'Top {n} Municípios — Severo Maria Eulálio Neto', fontsize=11, fontweight='bold', pad=10)

    max_v = max(values) if values else 1
    for i, (bar, x) in enumerate(zip(bars, items)):
        label = f'{fmt(x["my_v"])}  ({pct(x["my_v"], x["total"])})'
        ax.text(bar.get_width() + max_v*0.005, bar.get_y()+bar.get_height()/2,
                label, va='center', fontsize=7.5, color='#374151')
        if x['is_winner']:
            ax.text(bar.get_width()*0.02, bar.get_y()+bar.get_height()/2,
                    '★', va='center', fontsize=8, color='white')

    legend_el = [
        mpatches.Patch(color=(0.97,0.31,0.43), label='Município Vencido ★'),
        mpatches.Patch(color=(0.97,0.55,0.65), label='Município não Vencido'),
    ]
    ax.legend(handles=legend_el, loc='lower right', fontsize=8)
    ax.set_xlim(0, max_v * 1.22)
    fig.tight_layout()
    return chart_buf()

def chart_zones():
    """Bar chart: votes by zone."""
    zones_sorted = sorted(bz_sev.items(), key=lambda x: int(x[0]))
    zonas = [f'Z.{z}' for z, _ in zones_sorted]
    votes = [v for _, v in zones_sorted]
    clrs = [(0.97,0.31,0.43) if v >= np.percentile(votes, 70) else (0.97,0.65,0.73) for v in votes]

    fig, ax = plt.subplots(figsize=(13, 5))
    bars = ax.bar(range(len(zonas)), votes, color=clrs, edgecolor='white', linewidth=0.4, width=0.8)
    ax.set_xticks(range(len(zonas)))
    ax.set_xticklabels(zonas, fontsize=7.5, rotation=45, ha='right')
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v,_: f'{int(v):,}'.replace(',','.')))
    ax.set_title('Desempenho por Zona Eleitoral — Severo Maria Eulálio Neto', fontsize=11, fontweight='bold', pad=10)
    ax.set_ylabel('Votos', fontsize=9)

    # Top 3 labels
    top3_idx = sorted(range(len(votes)), key=lambda i: -votes[i])[:3]
    for i in top3_idx:
        ax.text(i, votes[i] + max(votes)*0.01, fmt(votes[i]),
                ha='center', va='bottom', fontsize=7.5, fontweight='bold', color='#111827')
    fig.tight_layout()
    return chart_buf()

def chart_comparison_top():
    """Side-by-side bar chart: Severo vs Georgiano in top 20 municipalities by combined votes."""
    combined = {}
    for muni in munis:
        sv = bm_sev.get(muni, 0)
        gv = bm_geo.get(muni, 0)
        if sv + gv > 0:
            combined[muni] = sv + gv
    top20 = sorted(combined, key=lambda m: -combined[m])[:20]
    labels = [tc(m) for m in top20]
    sev_vals = [bm_sev.get(m, 0) for m in top20]
    geo_vals = [bm_geo.get(m, 0) for m in top20]

    x = np.arange(len(labels))
    w = 0.4
    fig, ax = plt.subplots(figsize=(14, 6.5))
    b1 = ax.bar(x - w/2, sev_vals, w, label='Severo', color=MS_CLR, edgecolor='white', linewidth=0.5)
    b2 = ax.bar(x + w/2, geo_vals, w, label='Georgiano', color=MG_CLR, edgecolor='white', linewidth=0.5)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=40, ha='right', fontsize=8.5)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v,_: f'{int(v):,}'.replace(',','.')))
    ax.set_title('Comparativo de Votos — Severo vs Georgiano (Top 20 Municípios por Votos Combinados)',
                 fontsize=10.5, fontweight='bold', pad=10)
    ax.legend(fontsize=9, framealpha=0.9)
    ax.set_ylabel('Votos', fontsize=9)
    fig.tight_layout()
    return chart_buf()

def chart_rivals():
    """Horizontal bar chart of top rivals."""
    if not top_rivals:
        return None
    labels = [tc(r['name'])[:28] for r in top_rivals]
    vics   = [r['victories'] for r in top_rivals]
    munis_ = [r['munis'] for r in top_rivals]

    x  = np.arange(len(labels))
    w  = 0.38
    fig, ax = plt.subplots(figsize=(10, 5.5))
    b1 = ax.barh(x + w/2, vics,   w, label='Municípios Vencidos',     color=(0.97,0.31,0.43), edgecolor='white', linewidth=0.4)
    b2 = ax.barh(x - w/2, munis_, w, label='Municípios em Disputa',   color=(0.60,0.65,0.80), edgecolor='white', linewidth=0.4)
    ax.set_yticks(x)
    ax.set_yticklabels(labels, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel('Quantidade de Municípios', fontsize=9)
    ax.set_title('Principais Rivais — Municípios Vencidos vs. em Disputa', fontsize=10.5, fontweight='bold', pad=10)
    ax.legend(fontsize=8.5, loc='lower right')
    fig.tight_layout()
    return chart_buf()

def chart_swot_visual():
    """SWOT 4-quadrant visual."""
    S, W, O, T = SWOT
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    quads = [
        (axes[0,0], 'FORÇAS (S)', S, '#10b981', '#d1fae5'),
        (axes[0,1], 'FRAQUEZAS (W)', W, '#ef4444', '#fee2e2'),
        (axes[1,0], 'OPORTUNIDADES (O)', O, '#3b82f6', '#dbeafe'),
        (axes[1,1], 'AMEAÇAS (T)', T, '#f59e0b', '#fef3c7'),
    ]
    for ax, title, items, clr, bg in quads:
        ax.set_facecolor(bg)
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.axis('off')
        ax.text(0.5, 0.95, title, ha='center', va='top', fontsize=12, fontweight='bold',
                color=clr, transform=ax.transAxes)
        ax.axhline(0.88, color=clr, linewidth=2)
        y = 0.82
        for item in items:
            wrapped = _wrap(item, 55)
            for line in wrapped:
                ax.text(0.03, y, f'• {line}' if line == wrapped[0] else f'  {line}',
                        ha='left', va='top', fontsize=8.5, color='#1f2937',
                        transform=ax.transAxes)
                y -= 0.09
                if y < 0.05:
                    break
    fig.suptitle('Matriz SWOT — Severo Maria Eulálio Neto', fontsize=14, fontweight='bold',
                 color='#111827', y=1.01)
    fig.tight_layout(pad=0.8)
    return chart_buf()

def _wrap(text, width):
    words = text.split()
    lines, cur = [], ''
    for w in words:
        if len(cur) + len(w) + 1 <= width:
            cur = (cur + ' ' + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or ['']

# ═══════════════════════════════════════════════════════════════
# REPORTLAB HELPERS
# ═══════════════════════════════════════════════════════════════
SS = {}  # styles dict

def build_styles():
    def S(name, parent=None, **kw):
        base = SS.get(parent) if parent else ParagraphStyle('base')
        return ParagraphStyle(name, parent=base, **kw)
    SS['h1']    = S('h1',    fontName='Helvetica-Bold', fontSize=15, textColor=CDARK,  spaceAfter=3, spaceBefore=10, leading=18)
    SS['h2']    = S('h2',    fontName='Helvetica-Bold', fontSize=11, textColor=CDARK,  spaceAfter=2, spaceBefore=6,  leading=14)
    SS['h3']    = S('h3',    fontName='Helvetica-Bold', fontSize=9.5,textColor=CGRAY,  spaceAfter=2, spaceBefore=4,  leading=12)
    SS['body']  = S('body',  fontName='Helvetica',      fontSize=9,  textColor=CDARK,  leading=13)
    SS['small'] = S('small', fontName='Helvetica',      fontSize=7.5,textColor=CGRAY2, leading=10)
    SS['cap']   = S('cap',   fontName='Helvetica-Oblique', fontSize=7.5, textColor=CGRAY,
                    alignment=TA_CENTER, spaceAfter=5)
    SS['ctr']   = S('ctr',   fontName='Helvetica',      fontSize=9,  alignment=TA_CENTER)
    SS['bold']  = S('bold',  fontName='Helvetica-Bold', fontSize=9,  textColor=CDARK)
    SS['tag']   = S('tag',   fontName='Helvetica-Bold', fontSize=7,  textColor=CWHIT,  alignment=TA_CENTER)
    SS['item']  = S('item',  fontName='Helvetica',      fontSize=8.5,textColor=CDARK,  leading=12, leftIndent=8)
    SS['sub']   = S('sub',   fontName='Helvetica',      fontSize=7.5,textColor=CGRAY2, leading=10, leftIndent=8)

build_styles()

def P(text, style='body'):
    if isinstance(style, ParagraphStyle):
        return Paragraph(text, style)
    return Paragraph(text, SS[style])

def SP(h=3):
    return Spacer(1, h * mm)

def HR(clr=CBDR, thickness=0.5):
    return HRFlowable(width='100%', thickness=thickness, color=clr, spaceAfter=4, spaceBefore=4)

def section_header(title, subtitle='', color=CS):
    """Colored section header with optional subtitle."""
    tbl = Table([[P(f'<font color="white"><b>{title}</b></font>', 'h1')],
                 [P(f'<font color="#cbd5e1">{subtitle}</font>', 'small') if subtitle else '']],
                colWidths=[165*mm])
    tbl.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), color),
        ('ROWPADDING', (0,0), (-1,-1), (8, 6, 8, 2)),
        ('BOTTOMPADDING', (0,0), (-1,0), 4),
        ('TOPPADDING', (0,0), (-1,0), 10),
        ('BOTTOMPADDING', (0,1), (-1,1), 8),
    ]))
    return tbl

def kpi_table(items, cols=4, accent=CS):
    """
    items = list of (value_str, label_str, sub_str)
    """
    def cell(val, lbl, sub=''):
        inner = [
            [P(f'<font color="{accent.hexval()}">{val}</font>',
               ParagraphStyle('kv', fontName='Helvetica-Bold', fontSize=16,
                              textColor=accent, alignment=TA_CENTER))],
            [P(lbl, ParagraphStyle('kl', fontName='Helvetica-Bold', fontSize=7,
                                   textColor=CGRAY, alignment=TA_CENTER,
                                   textTransform='uppercase'))],
        ]
        if sub:
            inner.append([P(sub, ParagraphStyle('ks', fontName='Helvetica', fontSize=7,
                                                textColor=CGRAY2, alignment=TA_CENTER))])
        t = Table(inner, colWidths=[39*mm])
        t.setStyle(TableStyle([
            ('BACKGROUND',  (0,0), (-1,-1), CBGD),
            ('BOX',         (0,0), (-1,-1), 0.5, CBDR),
            ('TOPLINE',     (0,0), (-1,0),  3, accent),
            ('ROWPADDING',  (0,0), (-1,-1), (4, 5, 4, 4)),
            ('ROUNDEDCORNERS', [3]),
        ]))
        return t

    # Build rows of `cols` cells each
    rows, row = [], []
    cw = 39*mm
    for i, (v, l, s) in enumerate(items):
        row.append(cell(v, l, s))
        if len(row) == cols:
            rows.append(row); row = []
    if row:
        while len(row) < cols:
            row.append('')
        rows.append(row)

    outer = Table(rows, colWidths=[cw]*cols, rowHeights=None)
    outer.setStyle(TableStyle([
        ('ALIGN',      (0,0), (-1,-1), 'CENTER'),
        ('VALIGN',     (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 2),
        ('RIGHTPADDING',(0,0), (-1,-1), 2),
        ('TOPPADDING',  (0,0), (-1,-1), 2),
        ('BOTTOMPADDING',(0,0),(-1,-1), 2),
    ]))
    return outer

def simple_table(headers, rows, col_widths, col_aligns=None, header_color=CS, font_size=8, stripe=True):
    """Generic styled table."""
    if col_aligns is None:
        col_aligns = ['LEFT'] * len(headers)

    def hdr(t):
        return Paragraph(f'<font color="white"><b>{t}</b></font>',
                         ParagraphStyle('th', fontName='Helvetica-Bold', fontSize=font_size,
                                        textColor=CWHIT, alignment=TA_CENTER))

    def cell(t, align):
        ha = {'LEFT': TA_LEFT, 'RIGHT': TA_RIGHT, 'CENTER': TA_CENTER}[align]
        return Paragraph(str(t),
                         ParagraphStyle('td', fontName='Helvetica', fontSize=font_size,
                                        textColor=CDARK, alignment=ha, leading=font_size+2))

    data = [[hdr(h) for h in headers]]
    for row in rows:
        data.append([cell(str(v), col_aligns[i]) for i, v in enumerate(row)])

    style = [
        ('BACKGROUND',   (0,0), (-1,0),  header_color),
        ('ROWPADDING',   (0,0), (-1,-1), (4, 3, 4, 3)),
        ('GRID',         (0,0), (-1,-1), 0.3, CBDR),
        ('VALIGN',       (0,0), (-1,-1), 'MIDDLE'),
    ]
    if stripe:
        for i in range(1, len(data), 2):
            style.append(('BACKGROUND', (0,i), (-1,i), CBGD))

    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle(style))
    return t

# ═══════════════════════════════════════════════════════════════
# PAGE TEMPLATE (header / footer)
# ═══════════════════════════════════════════════════════════════
LOGO_TXT = 'Dashboard Eleitoral — Piauí 2022'
HDR_TXT  = 'Relatório: Dep. Severo Maria Eulálio Neto'

def on_first_page(cv, doc):
    """Cover page — drawn entirely via canvas."""
    # Dark background
    cv.setFillColor(colors.HexColor('#0f1117'))
    cv.rect(0, 0, PW, PH, fill=1, stroke=0)

    # Top accent bar (Severo color)
    cv.setFillColor(colors.HexColor('#f74f6e'))
    cv.rect(0, PH - 60*mm, PW, 60*mm, fill=1, stroke=0)

    # Diagonal decorative overlay
    cv.setFillColor(colors.HexColor('#be185d'))
    p = cv.beginPath()
    p.moveTo(0, PH)
    p.lineTo(PW * 0.55, PH)
    p.lineTo(0, PH - 60*mm)
    p.close()
    cv.drawPath(p, fill=1, stroke=0)

    # Small badge top-right
    cv.setFillColor(colors.HexColor('#1a1d27'))
    cv.roundRect(PW - 65*mm, PH - 55*mm, 55*mm, 12*mm, 2*mm, fill=1, stroke=0)
    cv.setFillColor(colors.white)
    cv.setFont('Helvetica-Bold', 8)
    cv.drawCentredString(PW - 37.5*mm, PH - 47*mm, LOGO_TXT)

    # DEPUTADO ESTADUAL tag
    cv.setFillColor(colors.HexColor('#1a1d27'))
    cv.roundRect(15*mm, PH - 85*mm, 70*mm, 9*mm, 2*mm, fill=1, stroke=0)
    cv.setFillColor(colors.HexColor('#f74f6e'))
    cv.setFont('Helvetica-Bold', 8.5)
    cv.drawString(18*mm, PH - 79.5*mm, '⬛  DEPUTADO ESTADUAL  •  PIAUÍ 2022')

    # Candidate name (large)
    cv.setFillColor(colors.white)
    cv.setFont('Helvetica-Bold', 36)
    cv.drawString(15*mm, PH - 110*mm, 'Severo Maria')
    cv.setFont('Helvetica-Bold', 36)
    cv.drawString(15*mm, PH - 126*mm, 'Eulálio Neto')

    # Subtitle
    cv.setFont('Helvetica', 13)
    cv.setFillColor(colors.HexColor('#c7d2fe'))
    cv.drawString(15*mm, PH - 140*mm, 'Relatório Detalhado de Desempenho Eleitoral')

    # Divider line
    cv.setStrokeColor(colors.HexColor('#f74f6e'))
    cv.setLineWidth(2)
    cv.line(15*mm, PH - 148*mm, PW - 15*mm, PH - 148*mm)

    # 4 KPI boxes
    kpis = [
        (fmt(tot_sev), 'Total de Votos'),
        (f'{rank_sev}º / {n_cands}', 'Colocação Geral'),
        (f'{len(muni_won)} / {len(muni_with_votes)}', 'Municípios Vencidos'),
        (f'{state_pct*100:.2f}%', 'Votos Válidos Estaduais'),
    ]
    box_w, box_h, gap = 42*mm, 28*mm, 4*mm
    total_w = len(kpis) * box_w + (len(kpis)-1) * gap
    start_x = (PW - total_w) / 2
    start_y = PH - 195*mm

    for i, (val, lbl) in enumerate(kpis):
        bx = start_x + i * (box_w + gap)
        cv.setFillColor(colors.HexColor('#1a1d27'))
        cv.roundRect(bx, start_y, box_w, box_h, 3*mm, fill=1, stroke=0)
        cv.setFillColor(colors.HexColor('#f74f6e'))
        cv.roundRect(bx, start_y + box_h - 2*mm, box_w, 2*mm, 1*mm, fill=1, stroke=0)
        cv.setFillColor(colors.white)
        cv.setFont('Helvetica-Bold', 18)
        cv.drawCentredString(bx + box_w/2, start_y + box_h - 14*mm, val)
        cv.setFont('Helvetica', 7.5)
        cv.setFillColor(colors.HexColor('#94a3b8'))
        cv.drawCentredString(bx + box_w/2, start_y + 5*mm, lbl)

    # Sub-metrics row
    metrics = [
        (f'{presence_rt*100:.0f}%', 'Presença no Estado'),
        (f'{win_rate*100:.1f}%', 'Taxa de Vitória'),
        (f'{len(bz_sev)} zonas', 'Cobertura Eleitoral'),
        (fmt(tot_geo - tot_sev), 'Deficit p/ 1º lugar'),
    ]
    start_y2 = start_y - 35*mm
    for i, (val, lbl) in enumerate(metrics):
        bx = start_x + i * (box_w + gap)
        cv.setFillColor(colors.HexColor('#1c2035'))
        cv.roundRect(bx, start_y2, box_w, 24*mm, 3*mm, fill=1, stroke=0)
        cv.setFillColor(colors.HexColor('#c7d2fe'))
        cv.setFont('Helvetica-Bold', 14)
        cv.drawCentredString(bx + box_w/2, start_y2 + 14*mm, val)
        cv.setFont('Helvetica', 7)
        cv.setFillColor(colors.HexColor('#64748b'))
        cv.drawCentredString(bx + box_w/2, start_y2 + 5*mm, lbl)

    # Bottom info
    cv.setFillColor(colors.HexColor('#1a1d27'))
    cv.rect(0, 0, PW, 18*mm, fill=1, stroke=0)
    cv.setFillColor(colors.HexColor('#64748b'))
    cv.setFont('Helvetica', 8)
    cv.drawCentredString(PW/2, 8*mm,
        f'Fonte: Tribunal Superior Eleitoral (TSE)   •   Eleições Gerais 2022   •   Gerado em {NOW}')

def on_later_pages(cv, doc):
    """Header and footer for content pages."""
    cv.saveState()
    # Header bar
    cv.setFillColor(colors.HexColor('#1e1b4b'))
    cv.rect(0, PH - 14*mm, PW, 14*mm, fill=1, stroke=0)
    cv.setFillColor(colors.HexColor('#f74f6e'))
    cv.rect(0, PH - 14*mm, 3*mm, 14*mm, fill=1, stroke=0)
    cv.setFillColor(colors.white)
    cv.setFont('Helvetica-Bold', 8)
    cv.drawString(8*mm, PH - 8.5*mm, HDR_TXT)
    cv.setFont('Helvetica', 7.5)
    cv.drawRightString(PW - 8*mm, PH - 8.5*mm, LOGO_TXT)
    # Footer
    cv.setStrokeColor(colors.HexColor('#e2e8f0'))
    cv.setLineWidth(0.4)
    cv.line(12*mm, 11*mm, PW - 12*mm, 11*mm)
    cv.setFillColor(colors.HexColor('#94a3b8'))
    cv.setFont('Helvetica', 7)
    cv.drawString(12*mm, 6*mm, f'Pág. {doc.page}  |  Fonte: TSE  |  Gerado em {NOW}')
    cv.drawRightString(PW - 12*mm, 6*mm, 'Dashboard Eleitoral Piauí 2022')
    cv.restoreState()

# ═══════════════════════════════════════════════════════════════
# BUILD PDF
# ═══════════════════════════════════════════════════════════════
doc = SimpleDocTemplate(
    OUTPUT,
    pagesize=A4,
    leftMargin=15*mm, rightMargin=15*mm,
    topMargin=20*mm, bottomMargin=18*mm,
)
FULL_W = 165*mm
HALF_W = 80.5*mm

story = [PageBreak()]  # first element after cover

# ─────────────────────────────────────────────────────
# SECTION 1: VISÃO GERAL
# ─────────────────────────────────────────────────────
story += [
    section_header('1 · Painel de Desempenho Geral',
                   f'Eleições Gerais do Estado do Piauí — {CARGO} — 2022'),
    SP(4),
]

top_muni  = muni_sorted_sev[0] if muni_sorted_sev else None
bot_muni  = muni_sorted_sev[-1] if muni_sorted_sev else None
kpi_items = [
    (fmt(tot_sev),              'Total de Votos',            f'{pct(tot_sev, tot_valid)} dos votos válidos'),
    (f'{rank_sev}º / {n_cands}','Colocação Geral',           'DEPUTADO ESTADUAL'),
    (f'{len(muni_with_votes)}','Municípios com Votos',       f'{presence_rt*100:.0f}% do total estadual'),
    (f'{len(muni_won)}',        'Municípios Vencidos',        f'Taxa de vitória: {win_rate*100:.1f}%'),
    (fmt(tot_geo - tot_sev),    'Deficit p/ Georgiano (1º)',  f'Georgiano: {fmt(tot_geo)} votos'),
    (f'{top5_conc*100:.0f}%',   'Conc. Top 5 Municípios',    f'Top 5: {fmt(top5_votes)} votos'),
]
story += [kpi_table(kpi_items, cols=3), SP(6)]

# Most/least voted municipalities + main competitor table
story += [P('📍 Destaque: Município Mais e Menos Votado', 'h2'), SP(2)]
hl_rows = []
if top_muni:
    hl_rows.append([
        '🥇 Mais Votado', tc(top_muni['muni']),
        fmt(top_muni['my_v']),
        pct(top_muni['my_v'], top_muni['total']),
        f'{top_muni["my_pos"]}º lugar',
        tc(top_muni['main_rival'][0])[:26] if top_muni['main_rival'] else '—',
    ])
if bot_muni:
    hl_rows.append([
        '📉 Menos Votado', tc(bot_muni['muni']),
        fmt(bot_muni['my_v']),
        pct(bot_muni['my_v'], bot_muni['total']),
        f'{bot_muni["my_pos"]}º lugar',
        tc(bot_muni['main_rival'][0])[:26] if bot_muni['main_rival'] else '—',
    ])

story += [
    simple_table(
        ['Destaque', 'Município', 'Votos', '% no Município', 'Posição', 'Principal Rival'],
        hl_rows,
        [22*mm, 38*mm, 18*mm, 22*mm, 18*mm, 47*mm],
        ['LEFT','LEFT','RIGHT','RIGHT','CENTER','LEFT'],
        header_color=CS,
    ),
    SP(5),
]

# Main competitor per municipality (top 25)
story += [P('🏆 Principal Concorrente por Município — Top 25 por Votos de Severo', 'h2'), SP(2)]
comp_rows = []
for x in muni_sorted_sev[:25]:
    rival_name = tc(x['main_rival'][0])[:30] if x['main_rival'] else '—'
    rival_v    = fmt(x['main_rival'][1]) if x['main_rival'] else '—'
    diff = x['my_v'] - x['main_rival'][1] if x['main_rival'] else 0
    won_tag = '✓ Venceu' if x['is_winner'] else '✗ Perdeu'
    comp_rows.append([
        tc(x['muni']), fmt(x['my_v']), f'{x["my_pos"]}º',
        rival_name, rival_v,
        ('+' if diff >= 0 else '') + fmt(diff), won_tag,
    ])
story += [
    simple_table(
        ['Município', 'Votos Severo', 'Pos.', 'Principal Rival', 'Votos Rival', 'Diferença', 'Resultado'],
        comp_rows,
        [36*mm, 22*mm, 10*mm, 42*mm, 22*mm, 20*mm, 18*mm],
        ['LEFT','RIGHT','CENTER','LEFT','RIGHT','RIGHT','CENTER'],
        header_color=CS,
    ),
    SP(3),
    P('★ = Município vencido por Severo.  Posição = colocação de Severo naquele município.', 'small'),
    PageBreak(),
]

# ─────────────────────────────────────────────────────
# SECTION 2: TOP MUNICÍPIOS (chart)
# ─────────────────────────────────────────────────────
story += [
    section_header('2 · Desempenho por Município', 'Ranking dos municípios com maior volume de votos'),
    SP(4),
]
buf_top = chart_top_munis(18)
story += [
    rl_img(buf_top, FULL_W),
    P('Barras vermelhas intensas = municípios vencidos. ★ indica vitória. Percentual = share do município.', 'cap'),
    SP(4),
]

# Full municipality table
story += [P('Relação Completa — Todos os Municípios com Votos', 'h2'), SP(2)]
full_rows = []
for i, x in enumerate(muni_sorted_sev, 1):
    rival_str = tc(x['main_rival'][0])[:28] + f" ({fmt(x['main_rival'][1])})" if x['main_rival'] else '—'
    full_rows.append([
        str(i), tc(x['muni']), fmt(x['my_v']),
        pct(x['my_v'], x['total']),
        f'{x["my_pos"]}º',
        '✓' if x['is_winner'] else '✗',
        rival_str,
    ])
story += [
    simple_table(
        ['#','Município','Votos','% Mun.','Pos.','Venceu','Principal Rival (Votos)'],
        full_rows,
        [8*mm, 38*mm, 20*mm, 16*mm, 10*mm, 12*mm, 61*mm],
        ['CENTER','LEFT','RIGHT','RIGHT','CENTER','CENTER','LEFT'],
        header_color=CS, font_size=7.5,
    ),
    PageBreak(),
]

# ─────────────────────────────────────────────────────
# SECTION 3: ZONA ELEITORAL
# ─────────────────────────────────────────────────────
story += [
    section_header('3 · Desempenho por Zona Eleitoral', 'Distribuição de votos nas 74 zonas do Piauí'),
    SP(4),
]
buf_zone = chart_zones()
story += [
    rl_img(buf_zone, FULL_W),
    P('Barras em vermelho intenso = zonas no top 30% de votos para Severo.', 'cap'),
    SP(5),
]

# Zone table
zone_sorted = sorted(bz_sev.items(), key=lambda x: -x[1])
story += [P('Tabela de Desempenho por Zona', 'h2'), SP(2)]
zone_rows = []
for i, (zona, votes) in enumerate(zone_sorted, 1):
    all_in_zona = sorted(
        [(n, (dep['by_zona'].get(n) or {}).get(zona, 0)) for n,_ in ranking],
        key=lambda x: -x[1]
    )
    all_in_zona = [(n,v) for n,v in all_in_zona if v > 0]
    total_zona  = sum(v for _,v in all_in_zona)
    pos_zona    = next((j+1 for j,(n,v) in enumerate(all_in_zona) if n==SEVERO), 0)
    zone_rows.append([str(i), f'Zona {zona}', fmt(votes), pct(votes, total_zona), f'{pos_zona}º', fmt(total_zona)])
story += [
    simple_table(
        ['#','Zona Eleitoral','Votos','% na Zona','Posição','Total Zona'],
        zone_rows,
        [10*mm, 38*mm, 22*mm, 20*mm, 16*mm, 24*mm],
        ['CENTER','LEFT','RIGHT','RIGHT','CENTER','RIGHT'],
        header_color=CS, font_size=8,
    ),
    PageBreak(),
]

# ─────────────────────────────────────────────────────
# SECTION 4: COMPARATIVO SEVERO vs GEORGIANO
# ─────────────────────────────────────────────────────
story += [
    section_header('4 · Comparativo: Severo vs Georgiano Fernandes',
                   'Análise paralela entre o 1º e 2º colocados no Deputado Estadual'),
    SP(5),
]

# Hero comparison table
hero_data = [
    [P('<b>Candidato</b>', 'h2'),
     P(f'<font color="#f74f6e"><b>Severo Maria Eulálio Neto</b></font>',
       ParagraphStyle('cn', fontName='Helvetica-Bold', fontSize=12, textColor=CS)),
     P(f'<font color="#4f6ef7"><b>Georgiano Fernandes Lima Neto</b></font>',
       ParagraphStyle('cn2', fontName='Helvetica-Bold', fontSize=12, textColor=CG))],
    ['Total de Votos', P(f'<b>{fmt(tot_sev)}</b>', 'bold'), P(f'<b>{fmt(tot_geo)}</b>', 'bold')],
    ['Colocação',      f'{rank_sev}º de {n_cands}',           f'{rank_geo}º de {n_cands}'],
    ['% Votos Válidos', pct(tot_sev, tot_valid),               pct(tot_geo, tot_valid)],
    ['Municípios com Votos', str(len(muni_with_votes)),
     str(len([m for m in munis if bm_geo.get(m,0)>0]))],
    ['Municípios Vencidos (entre si)',
     f'{len(sev_won_vs_geo)}',
     f'{len(geo_won_vs_sev)}'],
    ['Maior Município',
     f'{tc(muni_sorted_sev[0]["muni"])} ({fmt(muni_sorted_sev[0]["my_v"])})' if muni_sorted_sev else '—',
     f'{tc(max(bm_geo,key=bm_geo.get))} ({fmt(max(bm_geo.values()))})' if bm_geo else '—'],
    ['Diferença de Votos',
     P(f'<font color="#ef4444">−{fmt(tot_geo - tot_sev)}</font>', 'bold'),
     P(f'<font color="#10b981">+{fmt(tot_geo - tot_sev)}</font>', 'bold')],
]
hero_tbl = Table(hero_data, colWidths=[40*mm, 62*mm, 63*mm])
hero_tbl.setStyle(TableStyle([
    ('BACKGROUND',  (0,0),  (-1,0),  colors.HexColor('#1e1b4b')),
    ('TEXTCOLOR',   (0,0),  (-1,0),  CWHIT),
    ('BACKGROUND',  (1,0),  (1,0),   CSL),
    ('BACKGROUND',  (2,0),  (2,0),   CGL),
    ('ROWPADDING',  (0,0),  (-1,-1), (8, 5, 8, 5)),
    ('GRID',        (0,0),  (-1,-1), 0.4, CBDR),
    ('FONTNAME',    (0,1),  (0,-1),  'Helvetica-Bold'),
    ('FONTSIZE',    (0,0),  (-1,-1), 9),
    ('TEXTCOLOR',   (0,1),  (0,-1),  CGRAY),
    ('BACKGROUND',  (0,2),  (-1,2),  CBGD),
    ('BACKGROUND',  (0,4),  (-1,4),  CBGD),
    ('BACKGROUND',  (0,6),  (-1,6),  CBGD),
    ('VALIGN',      (0,0),  (-1,-1), 'MIDDLE'),
    ('TOPLINE',     (1,0),  (1,0),   4, CS),
    ('TOPLINE',     (2,0),  (2,0),   4, CG),
]))
story += [hero_tbl, SP(6)]

# Comparison chart
story += [P('Gráfico: Votos por Município — Top 20 Municípios Combinados', 'h2'), SP(2)]
buf_cmp = chart_comparison_top()
story += [rl_img(buf_cmp, FULL_W),
          P('Ordenado pelos municípios com maior soma de votos entre os dois candidatos.', 'cap'),
          SP(6)]

# Municipalities Severo won vs Georgiano
story += [P('Municípios onde Severo Venceu Georgiano', 'h2'), SP(2)]
sev_vs_geo_rows = []
for i, (muni, d_) in enumerate(sev_won_vs_geo[:30], 1):
    diff = d_['sev'] - d_['geo']
    sev_vs_geo_rows.append([
        str(i), tc(muni), fmt(d_['sev']), fmt(d_['geo']),
        f'+{fmt(diff)}', pct(diff, d_['total']),
    ])
story += [
    simple_table(
        ['#','Município','Votos Severo','Votos Georgiano','Diferença','Margem %'],
        sev_vs_geo_rows,
        [9*mm, 50*mm, 30*mm, 30*mm, 28*mm, 23*mm],
        ['CENTER','LEFT','RIGHT','RIGHT','RIGHT','RIGHT'],
        header_color=CS, font_size=8.5,
    ),
    SP(8),
]

# Municipalities Georgiano won
story += [P('Municípios onde Georgiano Venceu Severo', 'h2'), SP(2)]
geo_vs_sev_rows = []
for i, (muni, d_) in enumerate(geo_won_vs_sev[:30], 1):
    diff = d_['geo'] - d_['sev']
    geo_vs_sev_rows.append([
        str(i), tc(muni), fmt(d_['geo']), fmt(d_['sev']),
        f'+{fmt(diff)}', pct(diff, d_['total']),
    ])
story += [
    simple_table(
        ['#','Município','Votos Georgiano','Votos Severo','Diferença','Margem %'],
        geo_vs_sev_rows,
        [9*mm, 50*mm, 30*mm, 30*mm, 28*mm, 23*mm],
        ['CENTER','LEFT','RIGHT','RIGHT','RIGHT','RIGHT'],
        header_color=CG, font_size=8.5,
    ),
    PageBreak(),
]

# ─────────────────────────────────────────────────────
# SECTION 5: INSIGHTS — exatamente como no dashboard
# ─────────────────────────────────────────────────────
story += [
    section_header('5 · Insights por Candidato',
                   'Análise estratégica automática — replicada do Dashboard Eleitoral'),
    SP(5),
]

# FORTALEZAS
story += [
    P('🏆 Fortalezas — Municípios Dominados (margem > 10%)', 'h2'), SP(2),
]
frt_rows = []
for i, x in enumerate(strongholds, 1):
    frt_rows.append([
        str(i), tc(x['muni']), fmt(x['my_v']),
        f'+{fmt(x["margin"])}',
        f'{x["margin_pct"]*100:.1f}%',
        pct(x['my_v'], x['total']),
        tc(x['main_rival'][0])[:28] if x['main_rival'] else '—',
    ])
story += [
    simple_table(
        ['#','Município','Votos','Margem (votos)','Margem %','Share %','2º Colocado'],
        frt_rows,
        [9*mm, 42*mm, 20*mm, 24*mm, 20*mm, 16*mm, 39*mm],
        ['CENTER','LEFT','RIGHT','RIGHT','RIGHT','RIGHT','LEFT'],
        header_color=CGRN, font_size=8.5,
    ),
    SP(6),
]

# OPORTUNIDADES
story += [P('🚀 Oportunidades — Municípios Onde Severo Ficou Próximo de Vencer', 'h2'), SP(2)]
opp_rows = []
for i, x in enumerate(opportunities, 1):
    opp_rows.append([
        str(i), tc(x['muni']), fmt(x['my_v']), f'{x["my_pos"]}º',
        f'−{fmt(x["deficit"])}',
        f'{x["deficit_pct"]*100:.1f}%',
        tc(x['leader'][0])[:28],
    ])
story += [
    simple_table(
        ['#','Município','Votos','Pos.','Deficit (votos)','Deficit %','Líder'],
        opp_rows,
        [9*mm, 40*mm, 20*mm, 10*mm, 26*mm, 20*mm, 45*mm],
        ['CENTER','LEFT','RIGHT','CENTER','RIGHT','RIGHT','LEFT'],
        header_color=CBLUE, font_size=8.5,
    ),
    SP(6),
]

# PONTOS FRACOS
story += [P('⚠️ Pontos Fracos — Baixa Penetração (share < 5%)', 'h2'), SP(2)]
pw_rows = []
for i, x in enumerate(weak_zones, 1):
    pw_rows.append([
        str(i), tc(x['muni']), fmt(x['my_v']),
        f'{x["my_share"]*100:.1f}%',
        fmt(x['total']),
        tc(x['leader'][0])[:28],
    ])
if untapped:
    for j, x in enumerate(untapped[:6], 1):
        pw_rows.append([
            f'T{j}', tc(x['muni']) + ' (sem votos)', '0',
            '0%', fmt(x['total']), tc(x['leader'][0])[:28],
        ])
story += [
    simple_table(
        ['#','Município','Votos Severo','Share %','Total Mun.','Líder'],
        pw_rows,
        [10*mm, 50*mm, 24*mm, 18*mm, 22*mm, 46*mm],
        ['CENTER','LEFT','RIGHT','RIGHT','RIGHT','LEFT'],
        header_color=CYEL, font_size=8.5,
    ),
    SP(6),
]

# MAIORES RIVAIS
story += [P('⚔️ Maiores Rivais — Candidatos que Mais Venceram Severo', 'h2'), SP(2)]
riv_rows = []
for i, r in enumerate(top_rivals, 1):
    riv_rows.append([
        str(i), tc(r['name'])[:35],
        str(r['victories']),
        str(r['munis']),
        fmt(r['total_votes']),
    ])
story += [
    simple_table(
        ['#','Candidato Rival','Vitórias s/ Severo','Municípios em Disputa','Total Votos do Rival'],
        riv_rows,
        [9*mm, 62*mm, 30*mm, 36*mm, 33*mm],
        ['CENTER','LEFT','CENTER','CENTER','RIGHT'],
        header_color=CRED, font_size=8.5,
    ),
    SP(4),
]

buf_riv = chart_rivals()
if buf_riv:
    story += [SP(3), rl_img(buf_riv, FULL_W),
              P('Municípios vencidos = vitórias diretas do rival sobre Severo.', 'cap')]
story.append(PageBreak())

# ─────────────────────────────────────────────────────
# SECTION 6: RIVALIDADE POR MUNICÍPIO
# ─────────────────────────────────────────────────────
story += [
    section_header('6 · Rivalidade por Município',
                   'Municípios onde Severo perdeu com margem inferior a 25%'),
    SP(5),
]
riv_muni_rows = []
for i, x in enumerate(rivals_by_muni, 1):
    rival_n = tc(x['main_rival'][0])[:28] if x['main_rival'] else '—'
    rival_v = fmt(x['main_rival'][1]) if x['main_rival'] else '—'
    riv_muni_rows.append([
        str(i), tc(x['muni']), fmt(x['my_v']), f'{x["my_pos"]}º',
        rival_n, rival_v,
        f'−{fmt(x["deficit"])}',
        f'{x["deficit_pct"]*100:.1f}%',
    ])
story += [
    simple_table(
        ['#','Município','Votos Severo','Pos.','Principal Rival','Votos Rival','Deficit','Deficit %'],
        riv_muni_rows,
        [9*mm, 38*mm, 22*mm, 10*mm, 36*mm, 22*mm, 18*mm, 15*mm],
        ['CENTER','LEFT','RIGHT','CENTER','LEFT','RIGHT','RIGHT','RIGHT'],
        header_color=CRED, font_size=8.5,
    ),
    SP(6),
    P('Estes municípios representam as maiores oportunidades de reversão de resultado em pleitos futuros.',
      'small'),
    PageBreak(),
]

# ─────────────────────────────────────────────────────
# SECTION 7: RECOMENDAÇÕES ESTRATÉGICAS
# ─────────────────────────────────────────────────────
story += [
    section_header('7 · Recomendações Estratégicas de Campanha',
                   'Priorização automática baseada no desempenho eleitoral de 2022'),
    SP(5),
]

def recom_block(label, items, tag_color, tag_text, desc_fn):
    rows = []
    for x in items:
        rows.append([
            Table([[P(f'<font color="white"><b>{tag_text}</b></font>',
                      ParagraphStyle('tag', fontName='Helvetica-Bold', fontSize=7.5,
                                     textColor=CWHIT, alignment=TA_CENTER))]],
                  colWidths=[20*mm],
                  style=TableStyle([('BACKGROUND',(0,0),(-1,-1),tag_color),
                                    ('ROWPADDING',(0,0),(-1,-1),(3,4,3,4)),
                                    ('ROUNDEDCORNERS',[2])])),
            P(f'<b>{tc(x["muni"])}</b>',
              ParagraphStyle('rm', fontName='Helvetica-Bold', fontSize=9, textColor=CDARK)),
            P(desc_fn(x),
              ParagraphStyle('rd', fontName='Helvetica', fontSize=8, textColor=CGRAY, leading=11)),
        ])
    if not rows:
        return []
    t = Table(rows, colWidths=[22*mm, 38*mm, 105*mm])
    t.setStyle(TableStyle([
        ('VALIGN',     (0,0), (-1,-1), 'TOP'),
        ('ROWPADDING', (0,0), (-1,-1), (3, 4, 3, 4)),
        ('LINEBELOW',  (0,0), (-1,-2), 0.3, CBDR),
    ]))
    return [P(f'<b>{label}</b>', 'h2'), SP(2), t, SP(5)]

def desc_hot(x):
    return (f'2º lugar com {fmt(x["my_v"])} votos — deficit de apenas {fmt(x["deficit"])} '
            f'({x["deficit_pct"]*100:.1f}%). Município com {fmt(x["total"])} votos totais. '
            f'Rival líder: {tc(x["leader"][0])}. Alta chance de conversão com presença de campanha.')

def desc_med(x):
    return (f'{x["my_pos"]}º lugar com {fmt(x["my_v"])} votos — deficit de {fmt(x["deficit"])} '
            f'({x["deficit_pct"]*100:.1f}%). Município com {fmt(x["total"])} votos no total. '
            f'Investimento moderado pode reverter resultado.')

def desc_low(x):
    if x['my_v'] == 0:
        return (f'Território inexplorado — {fmt(x["total"])} votos totais sem nenhum voto de Severo. '
                f'Alto risco, alto potencial de retorno com presença de campanha.')
    return (f'Share atual de apenas {x["my_share"]*100:.1f}% — {fmt(x["total"])} votos totais. '
            f'Município com volume relevante e baixa penetração de Severo.')

story += recom_block('🔥 Prioridade ALTA — Conversão Imediata', recom_hot, CRED, '🔥 QUENTE', desc_hot)
story += recom_block('⚡ Prioridade MÉDIA — Oportunidade de Crescimento', recom_med, CYEL, '⚡ MÉDIO', desc_med)
story += recom_block('📢 Prioridade BAIXA — Expansão de Território', recom_low[:6], CGRAY, '📢 BAIXO', desc_low)
story.append(PageBreak())

# ─────────────────────────────────────────────────────
# SECTION 8: SWOT
# ─────────────────────────────────────────────────────
story += [
    section_header('8 · Matriz SWOT',
                   'Análise estratégica de Forças, Fraquezas, Oportunidades e Ameaças'),
    SP(5),
]
buf_swot = chart_swot_visual()
story += [
    rl_img(buf_swot, FULL_W),
    P('Matriz gerada automaticamente com base nos dados eleitorais de 2022.', 'cap'),
    SP(6),
]

# Textual SWOT detail tables
S, W, O, T = SWOT
quad_data = [
    ('Forças (Strengths)', S, CGRN,  CGRNL),
    ('Fraquezas (Weaknesses)', W, CRED,  CREDL),
    ('Oportunidades', O, CBLUE, CBLUL),
    ('Ameaças (Threats)', T, CYEL,  CYELL),
]
for qtitle, qitems, qclr, qbg in quad_data:
    rows = [[P(f'<b>• {item}</b>',
               ParagraphStyle('qi', fontName='Helvetica', fontSize=8.5, textColor=CDARK, leading=12))]
            for item in qitems]
    if rows:
        t = Table(
            [[P(f'<font color="white"><b>{qtitle}</b></font>',
                ParagraphStyle('qt', fontName='Helvetica-Bold', fontSize=10, textColor=CWHIT))]] + rows,
            colWidths=[FULL_W],
        )
        t.setStyle(TableStyle([
            ('BACKGROUND',  (0,0), (-1,0),  qclr),
            ('BACKGROUND',  (0,1), (-1,-1), qbg),
            ('ROWPADDING',  (0,0), (-1,-1), (8, 5, 8, 5)),
            ('GRID',        (0,0), (-1,-1), 0.3, CBDR),
            ('LEFTPADDING', (0,1), (-1,-1), 14),
        ]))
        story += [t, SP(3)]

story.append(PageBreak())

# ─────────────────────────────────────────────────────
# FINAL NOTE
# ─────────────────────────────────────────────────────
story += [
    SP(20),
    HRFlowable(width='100%', thickness=1, color=CS, spaceAfter=10),
    P('Sobre Este Relatório', 'h1'),
    SP(3),
    P('Este relatório foi gerado automaticamente com base nos dados oficiais do Tribunal Superior Eleitoral (TSE) '
      'referentes ao 1º turno das Eleições Gerais do Estado do Piauí, realizadas em 2 de outubro de 2022. '
      'Todos os cálculos de posicionamento, margens, taxas de vitória, insights e recomendações '
      'replicam fielmente a lógica do Dashboard Eleitoral Piauí 2022.', 'body'),
    SP(4),
    P('Candidato analisado: <b>Severo Maria Eulálio Neto</b>  |  Cargo: <b>Deputado Estadual</b>  |  '
      f'Data de geração: <b>{NOW}</b>', 'body'),
    SP(4),
    P('Comparativo incluído: <b>Georgiano Fernandes Lima Neto</b> (1º colocado no mesmo cargo).', 'body'),
]

# ═══════════════════════════════════════════════════════════════
# BUILD
# ═══════════════════════════════════════════════════════════════
print('Gerando PDF...')
doc.build(story, onFirstPage=on_first_page, onLaterPages=on_later_pages)
size = os.path.getsize(OUTPUT)
print(f'[OK] Relatório gerado: {OUTPUT}')
print(f'     Tamanho: {size:,} bytes = {size/1024:.0f} KB')
