"""Imagen (línea gráfica ER) del PosDespacho diario vs programa semanal."""
from render import (frame, kpi, var_html, esc, n0, n1, MESES, TECH_NAME, TECH_COLOR,
                    BLUE, GOLD, NAVY, G2, G3, GRID, DIV, CTX)
from parse_pds import pct

DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
TECH_NAME_POS = {**TECH_NAME, 'MEX': 'Importación oportunidad México'}
# nombres cortos para la leyenda del mix real del día
MIX_NAME = {'MEX': 'Importación México', 'COGEN': 'Ingenios', 'MOTORES': 'Motores', 'SOLAR': 'Solar', 'VAPOR': 'Vapor', 'HIDRO': 'Hidro', 'GAS': 'Turbinas de gas', 'CARIBE': 'Caribe'}


def fecha_larga(d):
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month-1]} {d.year}"


def signo(x, dec=0):
    f = f"{abs(x):,.{dec}f}"
    return ('+' if x >= 0 else '−') + f


def poe_chart(poe, W=952, H=240):
    if not poe: return ''
    vals = [p['poe'] for p in poe]
    lo, hi = 0, max(vals) * 1.18
    X0, X1, Y0, Y1 = 72, W - 10, 24, H - 34
    sx = lambda i: X0 + (X1 - X0) * (i + 0.5) / len(vals)
    sy = lambda v: Y1 - (Y1 - Y0) * (v - lo) / (hi - lo)
    step = 50 if hi > 150 else 25
    g = []
    for t in range(0, int(hi) + 1, step):
        g.append(f'<line x1="{X0}" y1="{sy(t):.1f}" x2="{X1}" y2="{sy(t):.1f}" stroke="{GRID}"/>'
                 f'<text x="{X0-8}" y="{sy(t)+5:.1f}" text-anchor="end" font-size="16" fill="{G3}" font-family="IBM Plex Mono">{t}</text>')
    # unidad del eje Y (pedido de Luis Pablo 2026-11-18: el eje debe llevar su dimensional)
    g.append(f'<text transform="translate(13,{(Y0+Y1)/2:.1f}) rotate(-90)" text-anchor="middle" font-size="14" fill="{G3}" font-family="IBM Plex Mono">US$/MWh</text>')
    # línea curva suave (spline monótono, sin rebasar 0) con indicadores (pedido de Luis Pablo 2026-11-30)
    imax = vals.index(max(vals)); imin = vals.index(min(vals)); avg = sum(vals) / len(vals)
    HALO = 'stroke="#fff" stroke-width="5" paint-order="stroke" stroke-linejoin="round"'
    g.append(f'<line x1="{X0}" y1="{sy(avg):.1f}" x2="{X1}" y2="{sy(avg):.1f}" stroke="{NAVY}" stroke-dasharray="5 4" stroke-width="1.5"/>')
    g.append(f'<text x="{X1-6}" y="{sy(avg)+19:.1f}" text-anchor="end" {HALO} font-size="13" fill="{NAVY}" font-family="IBM Plex Mono">prom. {avg:.2f}</text>')
    xs = [sx(i) for i in range(len(vals))]; ys = [sy(v) for v in vals]; n = len(xs)
    if n > 1:
        dx = [xs[i+1] - xs[i] for i in range(n-1)]; m = [(ys[i+1] - ys[i]) / dx[i] for i in range(n-1)]
        t = [m[0]] + [0 if m[i-1] * m[i] <= 0 else 2 / (1 / m[i-1] + 1 / m[i]) for i in range(1, n-1)] + [m[-1]]
        d = f'M{xs[0]:.1f},{ys[0]:.1f}'
        for i in range(n-1):
            h = dx[i]
            d += f' C{xs[i]+h/3:.1f},{ys[i]+t[i]*h/3:.1f} {xs[i+1]-h/3:.1f},{ys[i+1]-t[i+1]*h/3:.1f} {xs[i+1]:.1f},{ys[i+1]:.1f}'
        g.append(f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    for i, v in enumerate(vals):
        if i in (imax, imin): continue
        g.append(f'<circle cx="{sx(i):.1f}" cy="{sy(v):.1f}" r="4.2" fill="#fff" stroke="{BLUE}" stroke-width="2.2"/>')
    pm, pn = poe[imax], poe[imin]
    g.append(f'<circle cx="{sx(imax):.1f}" cy="{sy(vals[imax]):.1f}" r="7.5" fill="{GOLD}" stroke="{NAVY}" stroke-width="2"/>')
    g.append(f'<circle cx="{sx(imin):.1f}" cy="{sy(vals[imin]):.1f}" r="7" fill="{NAVY}" stroke="#fff" stroke-width="2"/>')
    ax = min(max(sx(imax), X0 + 120), X1 - 120)
    g.append(f'<text x="{ax:.1f}" y="{sy(vals[imax])-14:.1f}" text-anchor="middle" {HALO} font-size="13" font-weight="600" fill="{NAVY}" font-family="IBM Plex Mono">{vals[imax]:.2f} · {esc(pm["gen"])}</text>')
    if imin != imax:
        lx = min(sx(imin) + 76, X1 - 190)
        g.append(f'<line x1="{sx(imin)+9:.1f}" y1="{sy(vals[imin])-2:.1f}" x2="{lx-6:.1f}" y2="{sy(hi*0.075):.1f}" stroke="{NAVY}" stroke-width="1"/>'
                 f'<text x="{lx:.1f}" y="{sy(hi*0.075)+4:.1f}" {HALO} font-size="13" font-weight="600" fill="{NAVY}" font-family="IBM Plex Mono">{vals[imin]:.2f} · {esc(pn["gen"])}</text>')
    for i in range(0, len(vals), 3):
        g.append(f'<text x="{sx(i):.1f}" y="{H-8}" text-anchor="middle" font-size="14" fill="{G3}" font-family="IBM Plex Mono">{poe[i]["de"][:2]}h</text>')
    g.append(f'<line x1="{X0}" y1="{Y1}" x2="{X1}" y2="{Y1}" stroke="{NAVY}" stroke-width="2"/>')
    return f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(g)}</svg>'


def dem_chart(real, pmax=None, W=952, H=200):
    """Demanda SNI hora por hora (promedio de cada hora, MW) con la demanda máxima programada como referencia.
    No se dibuja la curva horaria de la hoja DEM del predespacho: su pico queda ~300 MW abajo de la
    'DEM. MAX POTENCIA' del mismo archivo, así que no es comparable hora por hora."""
    if not real: return ''
    vals = real + ([pmax] if pmax else [])
    lo = min(vals) * 0.92; hi = max(vals) * 1.06
    X0, X1, Y0, Y1 = 72, W - 10, 16, H - 34
    sx = lambda i: X0 + (X1 - X0) * (i + 0.5) / 24
    sy = lambda v: Y1 - (Y1 - Y0) * (v - lo) / (hi - lo)
    step = 250 if hi - lo > 700 else 100
    g = []
    for t in range(int(lo // step + 1) * step, int(hi) + 1, step):
        g.append(f'<line x1="{X0}" y1="{sy(t):.1f}" x2="{X1}" y2="{sy(t):.1f}" stroke="{GRID}"/>'
                 f'<text x="{X0-8}" y="{sy(t)+5:.1f}" text-anchor="end" font-size="15" fill="{G3}" font-family="IBM Plex Mono">{t:,}</text>')
    g.append(f'<text transform="translate(13,{(Y0+Y1)/2:.1f}) rotate(-90)" text-anchor="middle" font-size="14" fill="{G3}" font-family="IBM Plex Mono">MW</text>')
    HALO = 'stroke="#fff" stroke-width="5" paint-order="stroke"'
    if pmax:
        g.append(f'<line x1="{X0}" y1="{sy(pmax):.1f}" x2="{X1}" y2="{sy(pmax):.1f}" stroke="{G3}" stroke-width="1.8" stroke-dasharray="7 5"/>'
                 f'<text x="{X0+8}" y="{sy(pmax)-8:.1f}" {HALO} font-size="13" fill="{G2}" font-family="IBM Plex Mono">máx. programada {pmax:,.0f} MW</text>')
    xs = [sx(i) for i in range(24)]
    area = f'M{xs[0]:.1f},{Y1} ' + ' '.join(f'L{x:.1f},{sy(v):.1f}' for x, v in zip(xs, real)) + f' L{xs[-1]:.1f},{Y1} Z'
    g.append(f'<path d="{area}" fill="{BLUE}" fill-opacity="0.07"/>')
    g.append(f'<polyline points="{" ".join(f"{x:.1f},{sy(v):.1f}" for x, v in zip(xs, real))}" fill="none" stroke="{BLUE}" stroke-width="3.5" stroke-linejoin="round"/>')
    im = real.index(max(real))
    g.append(f'<circle cx="{xs[im]:.1f}" cy="{sy(real[im]):.1f}" r="7" fill="{GOLD}" stroke="{NAVY}" stroke-width="2"/>')
    g.append(f'<text x="{min(max(xs[im], X0+80), X1-80):.1f}" y="{sy(real[im])+26:.1f}" text-anchor="middle" {HALO} font-size="13" font-weight="600" fill="{NAVY}" font-family="IBM Plex Mono">{real[im]:,.0f} MW · {im+1:02d}h</text>')
    for i in range(0, 24, 3):
        g.append(f'<text x="{sx(i):.1f}" y="{H-8}" text-anchor="middle" font-size="14" fill="{G3}" font-family="IBM Plex Mono">{i+1:02d}h</text>')
    g.append(f'<line x1="{X0}" y1="{Y1}" x2="{X1}" y2="{Y1}" stroke="{NAVY}" stroke-width="2"/>')
    return f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(g)}</svg>'


def mix_bar(rows):
    """Barra 100 % con el mix real del día por tecnología."""
    r = sorted([x for x in rows if x['real'] > 0.5], key=lambda x: -x['real'])
    tot = sum(x['real'] for x in r)
    if not tot: return ''
    segs = ''.join(f'<div style="width:{x["real"]/tot*100:.2f}%;background:{TECH_COLOR.get(x["tech"], CTX)};height:30px"></div>' for x in r)
    leg = ''.join(f'<div style="display:flex;align-items:center;gap:6px;font-size:15px;white-space:nowrap"><div style="width:13px;height:13px;background:{TECH_COLOR.get(x["tech"], CTX)};flex-shrink:0"></div>'
                  f'{esc(MIX_NAME.get(x["tech"], TECH_NAME_POS.get(x["tech"], x["tech"])))} <span class="mono" style="color:{G2};font-size:15px">{x["real"]/tot*100:.1f}%</span></div>' for x in r)
    return (f'<div style="display:flex;border:1px solid {DIV}">{segs}</div>'
            f'<div style="display:grid;grid-template-columns:repeat(4,auto);justify-content:space-between;gap:4px 14px;margin-top:10px">{leg}</div>')


def diverging(rows, label_key, maxabs, show_vals=True):
    """Barras divergentes: positivas (real > programado) en azul a la derecha, negativas en gris a la izquierda."""
    out = ''
    for r in rows:
        d = r['diff']; w = abs(d) / maxabs * 50 if maxabs else 0
        p = pct(r['real'], r['prog']) if r['prog'] > 0.5 else None
        ptxt = f"{signo(p,1)}%" if p is not None else '—'
        bar = (f'<div style="position:absolute;left:50%;width:{w:.1f}%;height:10px;background:{BLUE}"></div>' if d > 0 else
               f'<div style="position:absolute;right:50%;width:{w:.1f}%;height:10px;background:{CTX}"></div>')
        out += f"""<div style="margin-bottom:9px">
<div style="display:flex;justify-content:space-between;font-size:18px;gap:10px"><span>{esc(r[label_key])}</span>
<span class="mono" style="font-weight:600;color:{BLUE if d>0 else G2};white-space:nowrap">{signo(d,0)} MWh <span style="font-weight:400;font-size:14px">{ptxt}</span></span></div>
<div style="display:flex;align-items:center;gap:10px;margin-top:4px">
<div style="position:relative;flex:1;height:10px;background:{GRID}">{bar}<div style="position:absolute;left:50%;top:-3px;width:2px;height:16px;background:{NAVY}"></div></div>
{f'<span class="mono" style="font-size:14px;color:{G3};white-space:nowrap">{n0(r["real"])} / {n0(r["prog"])}</span>' if show_vals else ''}</div>
</div>"""
    return out


def build_pos(c):
    d = c['date']
    dp = pct(c['dem_real'], c['dem_prog'])
    dia = f"{DIAS[d.weekday()].capitalize()} {d.day} {MESES[d.month-1]}"
    if abs(dp) < 0.1:      # diferencia prácticamente nula: no se muestra el porcentaje
        title = f"{dia}: demanda igual a lo programado"
    else:
        title = f"{dia}: demanda {abs(dp):.1f}% {'bajo' if dp < 0 else 'sobre'} lo programado"
    subtitle = f"PosDespacho vs programa semanal (sem. {c['week']}) · {d.day} de {MESES[d.month-1]} {d.year}"

    kp = ''.join([
        kpi('GENERACIÓN TOTAL REAL', n0(c['total_gen']), 'MWh', ''),
        kpi('DEMANDA SNI', n0(c['dem_real']), 'MWh',
            f'<span style="font-size:16px;color:{G2}">prog {n0(c["dem_prog"])} · </span>{var_html(dp, 13)}'),
        kpi('DEMANDA MÁXIMA', n0(c['dmax']) if c['dmax'] else '—', 'MW',
            f'<span style="font-size:17px;color:{G2}">a las {c["dmax_hora"] or "—"}</span>'),
        kpi('POE PROMEDIO US$/MWh', f"{c['poe_prom']:.2f}" if c['poe_prom'] else '—', '',
            (f'<div style="font-size:15px;color:{G2};line-height:1.45">máx <b style="color:{NAVY}">{c["poe_max"]["poe"]:.2f}</b> · {c["poe_max"]["de"][:2]}h<br>'
             f'mín <b style="color:{NAVY}">{c["poe_min"]["poe"]:.2f}</b> · {c["poe_min"]["de"][:2]}h</div>') if c['poe_max'] else ''),
    ])
    poe = f"""<div><div class="sec">PRECIO DE OPORTUNIDAD (POE) POR HORA · US$/MWh</div>{poe_chart(c['poe'], H=165)}</div>"""
    dem = (f"""<div><div class="sec">DEMANDA SNI POR HORA · MW</div>{dem_chart(c['dem_h'], c.get('dem_pmax_prog'), H=165)}</div>"""
           if c.get('dem_h') else '')
    mixr = f"""<div><div class="sec">MIX REAL DEL DÍA · GENERACIÓN + IMPORTACIÓN · {n0(sum(r['real'] for r in c['tech_rows']))} MWh</div>{mix_bar(c['tech_rows'])}</div>"""

    trows = [{**r, 'name': TECH_NAME_POS.get(r['tech'], r['tech'])} for r in c['pos3'] + c['neg3']]
    allr = trows + ([{**c['chx_row'], 'name': 'Chixoy'}] if c['chx_row'] else [])
    mx = max((abs(r['diff']) for r in allr), default=1)
    tech = f"""<div style="flex:1"><div class="sec">POR TECNOLOGÍA · REAL / PROGRAMADO</div>
{diverging(trows, 'name', mx)}

</div>"""

    ch = c['chixoy']; cr = c['chx_row']
    chx = f"""<div style="flex:0.8"><div class="sec">CHIXOY</div>
<div class="mono" style="display:flex;flex-direction:column;gap:18px">
 <div><div style="font-size:16px;color:{G2}">COTA DEL EMBALSE</div><div style="font-size:36px;font-weight:600">{ch.get('cota', 0):,.2f}<span style="font-size:18px;color:{G2}"> msnm</span></div></div>
 <div><div style="font-size:16px;color:{G2}">CAUDAL ENTRANTE</div><div style="font-size:36px;font-weight:600">{ch.get('q_prom') or ch.get('q_ent') or 0:,.1f}<span style="font-size:18px;color:{G2}"> m³/s</span></div>
  <div style="font-size:16px;color:{G2}">máx {ch.get('q_max', 0):,.1f} · mín {ch.get('q_min', 0):,.1f}</div></div>
 {f'<div><div style="font-size:16px;color:{G2}">ENERGÍA REAL VS PROG.</div><div style="font-size:26px;font-weight:600">{n0(cr["real"])} <span style="color:{G3}">/</span> {n0(cr["prog"])}<span style="font-size:17px;color:{G2}"> MWh</span></div>{var_html(pct(cr["real"], cr["prog"]), 14)}</div>' if cr else ''}
</div></div>"""

    mxp = max((abs(r['diff']) for r in c['top_plants']), default=1)
    plants = f"""<div><div class="sec">TOP 4 DIFERENCIAS POR PLANTA · REAL / PROGRAMADO</div>
<div style="display:grid;grid-template-columns:1fr 1fr;column-gap:48px">{diverging(c['top_plants'][:4], 'name', mxp)}</div>
<div class="mono" style="font-size:14px;color:{G3}">Cascadas, bloques y unidades sumados como una sola planta (p. ej. Renace I–IV, INDE, Xacbal + Delta).</div></div>"""

    body = f"""<div style="display:flex;gap:24px">{kp}</div>{poe}{dem}{mixr}
<div style="display:flex;gap:48px">{tech}{chx}</div>{plants}"""
    return frame('MERCADO MAYORISTA · POSDESPACHO DIARIO', title, subtitle, body,
                 f"AMM · PosDespacho {d:%d/%m/%Y} · sem. {c['week']}", 1756, gap=20)


def texto_pos(c):
    d = c['date']
    def lt(r, name):
        p = pct(r['real'], r['prog']) if r['prog'] > 0.5 else None
        return (f"{'📈' if r['diff'] > 0 else '📉'} {name}: {n0(r['real'])} vs {n0(r['prog'])} MWh "
                f"({signo(r['diff'])} MWh / {signo(p,1)+'%' if p is not None else '—'})")
    L = [f"📊 *PosDespacho vs Programa Semanal — {DIAS[d.weekday()].upper()} {d:%d/%m/%Y}*", '',
         f"• Generación Total real: {n1(c['total_gen'])} MWh",
         f"• Demanda SNI: {n1(c['dem_real'])} MWh real vs {n1(c['dem_prog'])} MWh programada ({signo(c['dem_real']-c['dem_prog'],1)})",
         f"• Demanda máxima: {c['dmax']:,.2f} MW a las {c['dmax_hora']}" if c['dmax'] else '',
         f"• POE: promedio {c['poe_prom']:.2f} US$/MWh · máx {c['poe_max']['poe']:.2f} ({c['poe_max']['gen']}) · mín {c['poe_min']['poe']:.2f} ({c['poe_min']['gen']})",
         f"• Chixoy: cota {c['chixoy'].get('cota', 0):,.2f} msnm · caudal entrante {c['chixoy'].get('q_prom', 0):.1f} m³/s (máx {c['chixoy'].get('q_max', 0):.1f} · mín {c['chixoy'].get('q_min', 0):.1f})",
         '', '*Por tecnología — mayores desviaciones (Real vs. Programado, MWh)*']
    L += [lt(r, TECH_NAME_POS.get(r['tech'], r['tech'])) for r in c['pos3']]
    L += ['']
    L += [lt(r, TECH_NAME_POS.get(r['tech'], r['tech'])) for r in c['neg3']]
    if c['chx_row']: L += [lt(c['chx_row'], 'Chixoy')]
    L += ['', '*Top 5 diferencias por planta*']
    for r in c['top_plants']:
        p = pct(r['real'], r['prog']) if r['prog'] > 0.5 else None
        L.append(f"{'📈' if r['diff'] > 0 else '📉'} {r['name']}: real {n1(r['real'])} / prog {n1(r['prog'])} MWh "
                 f"({signo(r['diff'],1)} MWh / {signo(p,1)+'%' if p is not None else '—'})")
    return '\n'.join(x for x in L if x is not None)
