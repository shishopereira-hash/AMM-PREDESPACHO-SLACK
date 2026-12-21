"""Imágenes semanales de hidroeléctricas (sin Chixoy), línea gráfica ER, 1080 x 1756 (mismo tamaño que el posdespacho).

1. Pronóstico hidro de la semana N: programa vigente vs real de la semana N-1, centrales que más aportan y
   bloque de política operativa (turbinas de vapor convocadas y Chixoy con su valor del agua).
2. Real vs programado de la semana N-1: por día y por central.

Uso:
  python programa/hidro_semanal.py <carpeta_predespachos> <carpeta_posdespachos> <semana N> <carpeta_salida>
La carpeta de posdespachos puede tener archivos 'PDyyyymmdd.xlsx' (repo) o 'DD mes yyyy.xlsx' (carpeta de la AMM),
en subcarpetas.
"""
import sys, re, json, math, asyncio, unicodedata, datetime as dt
from pathlib import Path
import openpyxl
sys.path.insert(0, str(Path(__file__).parent))
from render import frame, kpi, var_html, esc, n0, n1, to_png, BLUE, GOLD, NAVY, G2, G3, GRID, DIV, MESES

ALTO = 1756
MES_L = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
DIAS = ['lun', 'mar', 'mié', 'jue', 'vie', 'sáb', 'dom']
CODIGOS = json.loads((Path(__file__).parent.parent / 'data' / 'hidro_codigos.json').read_text(encoding='utf-8'))
# Turbinas de vapor: nombre en ENERGIA -> código CVG
VAPOR_CV = {'SAN JOSE': 'SJO-C', 'LA LIBERTAD': 'LLI-C', 'GENERADORA COSTA SUR': 'GCS-C', 'JAGUAR ENERGY UNIDAD 1': 'JEN-C',
            'JAGUAR ENERGY UNIDAD 2': 'JEN-C', 'SAN ISIDRO': 'ISI-B', 'LAS PALMAS II': 'LPA-C', 'ARIZONA VAPOR NO. 1': 'ARI-V',
            'GENERADORA DEL ATLANTICO (VAPOR)': 'GAT-V'}
NOMBRE_CORTO = {'JAGUAR ENERGY UNIDAD 1': 'Jaguar Energy U1', 'JAGUAR ENERGY UNIDAD 2': 'Jaguar Energy U2',
                'LAS PALMAS II': 'Las Palmas II', 'GENERADORA COSTA SUR': 'Costa Sur', 'LA LIBERTAD': 'La Libertad',
                'SAN ISIDRO': 'San Isidro', 'SAN JOSE': 'San José', 'ARIZONA VAPOR NO. 1': 'Arizona Vapor',
                'GENERADORA DEL ATLANTICO (VAPOR)': 'Gen. del Atlántico vapor'}


def norm(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode()).strip().upper()


def bonito(n):
    """Nombre de central para mostrar."""
    t = (' ' + n.title() + ' ').replace('Hidroelectrica ', '').replace('Hidroeléctrica ', '').replace(' Hidro ', ' ')
    for a, b in ((' Iii ', ' III '), (' Iv ', ' IV '), (' Ii ', ' II ')):
        t = t.replace(a, b)
    return t.strip()


# ---------------------------------------------------------------- lectura de predespachos
def leer_pds(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    rows = list(wb['ENERGIA'].iter_rows(values_only=True))
    fr = next(i for i, r in enumerate(rows) if any(isinstance(c, dt.datetime) for c in r[2:9]))
    fechas = [c.date() if isinstance(c, dt.datetime) else None for c in rows[fr][2:9]]
    lab = [(i, norm(r[1])) for i, r in enumerate(rows) if r[1]]

    def bloque(ini, fin):
        out, on = {}, False
        for i, l in lab:
            if l == ini: on = True; continue
            if on and l == fin: break
            if on: out[l] = [float(x) if isinstance(x, (int, float)) else 0.0 for x in rows[i][2:9]]
        return out
    pot = {}
    for r in wb['POTENCIA'].iter_rows(values_only=True):
        if r[1] and any(isinstance(x, (int, float)) for x in r[2:9]):
            pot[norm(r[1])] = max(pot.get(norm(r[1]), 0), max(float(x) for x in r[2:9] if isinstance(x, (int, float))))
    cv = {}
    for r in wb['CVG'].iter_rows(values_only=True):
        c = [x for x in r if x is not None]
        if len(c) >= 5 and isinstance(c[2], (int, float)) and isinstance(c[3], dt.datetime):
            cv.setdefault(str(c[0]).strip(), []).append((c[3].date(), c[4].date(), float(c[2])))
    parcial = {}
    rp = [[x for x in r if x is not None] for r in wb['Cargas parciales'].iter_rows(values_only=True)]
    for i, r in enumerate(rp):
        if r and isinstance(r[0], str) and re.match(r'^[A-Z0-9]+-[A-Z]\d*$', r[0].strip()) and i + 1 < len(rp):
            nums = [x for x in rp[i + 1] if isinstance(x, (int, float))]
            rangos = [x for x in r[1:] if isinstance(x, str) and x.strip().startswith('[')]
            if nums: parcial[r[0].strip()] = (rangos[0] if rangos else '', nums[0])
    return dict(fechas=fechas, hidro=bloque('PLANTAS HIDRAULICAS', 'PLANTAS EOLICAS'),
                vapor=bloque('TURBINAS DE VAPOR', 'GEOTERMICAS'), pot=pot, cv=cv, parcial=parcial, archivo=Path(path).name)


def archivos_semana(carpeta, n):
    fs = sorted(Path(carpeta).glob(f'{n:02d}_PDS*.xlsx'))
    out = []
    for f in fs:
        m = re.search(r'PDS(?:REP)?(\d{8})(?:\((\d+)\))?', f.name)
        ini = dt.datetime.strptime(m.group(1), '%Y%m%d').date()
        out.append((ini, int(m.group(2) or 0), f))
    out.sort(key=lambda x: (x[1], x[0]))
    return [(ini, leer_pds(f)) for ini, k, f in out]


def programa(versiones):
    """Programa vigente por día: el último archivo cuya fecha de inicio es <= ese día."""
    base = versiones[0][1]
    dias = base['fechas']
    vig = {}
    for d in dias:
        src = [v for ini, v in versiones if ini <= d][-1]
        vig[d] = (src, src['fechas'].index(d))
    return base, dias, vig


def hidro_dia(src, j, sin_chx=True):
    return sum(v[j] for k, v in src['hidro'].items() if not (sin_chx and k == 'CHIXOY'))


# ---------------------------------------------------------------- lectura de posdespachos
def _buscar_pos(carpeta, d):
    c = Path(carpeta)
    for pat in (f'**/PD{d:%Y%m%d}.xlsx', f'**/{d.day:02d} {MES_L[d.month-1]} {d.year}.xlsx', f'**/{d.day} {MES_L[d.month-1]} {d.year}.xlsx'):
        hits = list(c.glob(pat))
        if hits: return hits[0]
    return None


def real_dia(carpeta, d):
    f = _buscar_pos(carpeta, d)
    if not f: return None
    ws = openpyxl.load_workbook(f, read_only=True, data_only=True)['Carga Horaria']
    rows = list(ws.iter_rows(min_row=1, max_row=12, values_only=True))
    hi = next(i for i, r in enumerate(rows) if r and 'CHX-H' in [str(c).strip() if c else '' for c in r])
    h = [str(c).strip() if c else '' for c in rows[hi]]
    v = rows[hi + 1]
    return {h[j]: float(v[j]) for j in range(len(h)) if h[j] and isinstance(v[j], (int, float))}


es_h = lambda k: re.match(r'^[A-Z0-9&]+-H\d*$', k) is not None


def real_semana(carpeta, dias):
    out = {}
    for d in dias:
        r = real_dia(carpeta, d)
        if r is not None: out[d] = r
    return out


def real_hidro(r):  return sum(v for k, v in r.items() if es_h(k) and not k.startswith('CHX'))
def real_planta(r, nombre): return sum(r.get(c, 0) for c in CODIGOS.get(nombre, []))


# ---------------------------------------------------------------- piezas gráficas
def sec(t): return f'<div class="sec" style="font-size:19px">{esc(t)}</div>'


def fdia(d): return f"{DIAS[d.weekday()]} {d.day}"


def rango(dias):
    a, b = dias[0], dias[-1]
    return f"{a.day} {MESES[a.month-1]} al {b.day} {MESES[b.month-1]} {b.year}" if a.month != b.month else f"{a.day} al {b.day} {MESES[b.month-1]} {b.year}"


def barras_pronostico(dias, prog, ref, sem_ref):
    W, H, top, bot, left = 952, 240, 38, 42, 8
    vmax = max(prog + [x for x in ref if x is not None]) * 1.12
    bw = (W - left) / len(dias)
    imax = prog.index(max(prog))
    y = lambda v: top + (H - top - bot) * (1 - v / vmax)
    s = []
    for g in range(1, 5):
        gv = vmax / 4.4 * g
    for i, (d, p, r) in enumerate(zip(dias, prog, ref)):
        x0 = left + i * bw + bw * 0.18; w = bw * 0.64
        col = GOLD if i == imax else BLUE
        s.append(f'<rect x="{x0:.1f}" y="{y(p):.1f}" width="{w:.1f}" height="{y(0)-y(p):.1f}" fill="{col}"/>')
        ytxt = min(y(p), y(r) if r is not None else y(p)) - 10
        s.append(f'<text x="{x0+w/2:.1f}" y="{ytxt:.1f}" text-anchor="middle" font-family="IBM Plex Mono" font-size="22" font-weight="600" fill="{NAVY}">{p/1000:.1f}</text>')
        if r is not None:
            s.append(f'<line x1="{x0-6:.1f}" x2="{x0+w+6:.1f}" y1="{y(r):.1f}" y2="{y(r):.1f}" stroke="{NAVY}" stroke-width="4"/>')
            s.append(f'<text x="{x0+w/2:.1f}" y="{y(0)-14:.1f}" text-anchor="middle" font-family="IBM Plex Mono" font-size="16" fill="#fff">S{sem_ref} {r/1000:.1f}</text>')
        s.append(f'<text x="{x0+w/2:.1f}" y="{H-18:.1f}" text-anchor="middle" font-family="IBM Plex Mono" font-size="19" fill="{G2}">{fdia(d)}</text>')
    s.append(f'<line x1="0" x2="{W}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="{NAVY}" stroke-width="2"/>')
    return f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(s)}</svg>'


def barras_real_prog(dias, prog, real):
    W, H, top, bot, left = 952, 360, 40, 52, 8
    vmax = max(prog + [x for x in real if x is not None]) * 1.14
    bw = (W - left) / len(dias)
    y = lambda v: top + (H - top - bot) * (1 - v / vmax)
    s = []
    for i, (d, p, r) in enumerate(zip(dias, prog, real)):
        gx = left + i * bw + bw * 0.12; w = bw * 0.36
        s.append(f'<rect x="{gx:.1f}" y="{y(p):.1f}" width="{w:.1f}" height="{y(0)-y(p):.1f}" fill="#C9D3E2"/>')
        s.append(f'<text x="{gx+w/2:.1f}" y="{y(p)-8:.1f}" text-anchor="middle" font-family="IBM Plex Mono" font-size="17" fill="{G2}">{p/1000:.1f}</text>')
        if r is not None:
            s.append(f'<rect x="{gx+w+4:.1f}" y="{y(r):.1f}" width="{w:.1f}" height="{y(0)-y(r):.1f}" fill="{BLUE}"/>')
            s.append(f'<text x="{gx+w*1.5+4:.1f}" y="{y(r)-8:.1f}" text-anchor="middle" font-family="IBM Plex Mono" font-size="17" font-weight="600" fill="{NAVY}">{r/1000:.1f}</text>')
            pc = (r / p - 1) * 100 if p else 0
            col = BLUE if pc >= 0 else G2
            s.append(f'<text x="{gx+w+2:.1f}" y="{y(0)+28:.1f}" text-anchor="middle" font-family="IBM Plex Mono" font-size="17" font-weight="600" fill="{col}">{"+" if pc>=0 else "−"}{abs(pc):.0f}%</text>')
        s.append(f'<text x="{gx+w+2:.1f}" y="{H-4:.1f}" text-anchor="middle" font-family="IBM Plex Mono" font-size="19" fill="{G2}">{fdia(d)}</text>')
    s.append(f'<line x1="0" x2="{W}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="{NAVY}" stroke-width="2"/>')
    ley = (f'<div class="mono" style="display:flex;gap:28px;font-size:18px;color:{G2};margin-bottom:6px">'
           f'<span><span style="display:inline-block;width:16px;height:16px;background:#C9D3E2;margin-right:8px;vertical-align:-2px"></span>programado vigente</span>'
           f'<span><span style="display:inline-block;width:16px;height:16px;background:{BLUE};margin-right:8px;vertical-align:-2px"></span>real</span>'
           f'<span>GWh por día · % real vs programado</span></div>')
    return ley + f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(s)}</svg>'


def tabla_centrales(filas, cols, fmt_bar_max, color=BLUE):
    th = ''.join(f'<th style="text-align:{a};padding:0 0 10px {pl}px;font-weight:500;font-size:16px;letter-spacing:.06em;color:{G2}">{esc(t)}</th>'
                 for t, a, pl in cols)
    tr = ''
    for f in filas:
        w = 230 * f['bar'] / fmt_bar_max if fmt_bar_max else 0
        tr += (f'<tr style="border-top:1px solid {DIV}"><td style="padding:6px 0;font-family:Space Grotesk;font-size:23px;color:{f.get("col", NAVY)}">{esc(f["n"])}</td>'
               f'<td style="padding:6px 0 6px 14px"><div style="height:16px;width:{w:.0f}px;background:{f.get("barcol", color)}"></div></td>'
               + ''.join(f'<td style="padding:6px 0 6px 18px;text-align:right;font-size:21px;{st}">{v}</td>' for v, st in f['vals']) + '</tr>')
    return f'<table class="mono" style="width:100%"><tr>{th}</tr>{tr}</table>'


def pct(a, b): return (a / b - 1) * 100 if b else None


# ---------------------------------------------------------------- imagen 1: pronóstico
def build_pronostico(n, carpeta_pds, carpeta_pos):
    vers_n = archivos_semana(carpeta_pds, n); vers_a = archivos_semana(carpeta_pds, n - 1)
    base_n, dias_n, vig_n = programa(vers_n); base_a, dias_a, vig_a = programa(vers_a)
    real_a = real_semana(carpeta_pos, dias_a)
    prog_n = [hidro_dia(*vig_n[d]) for d in dias_n]
    prog_n_orig = [hidro_dia(base_n, j) for j in range(7)]
    orig_a = sum(hidro_dia(base_a, j) for j in range(7))
    vig_a_tot = sum(hidro_dia(*vig_a[d]) for d in dias_a)
    ra = [real_hidro(real_a[d]) if d in real_a else None for d in dias_a]
    real_a_tot = sum(x for x in ra if x is not None)
    falta = [d for d in dias_a if d not in real_a]
    P, Po = sum(prog_n), sum(prog_n_orig)
    v_real = pct(P, real_a_tot)
    # título según el dato
    if abs(v_real) < 2:
        title = f"Semana {n}: el agua programada iguala lo real de la semana {n-1}"
    elif v_real > 0:
        title = f"Semana {n}: el agua programada sube {v_real:.1f}% sobre lo real de la semana {n-1}"
    else:
        title = f"Semana {n}: el agua programada baja {abs(v_real):.1f}% contra lo real de la semana {n-1}"
    subtitle = f"Hidroeléctricas sin Chixoy · programa semanal {rango(dias_n)}, GWh"
    kp = ''.join([
        kpi(f'PROGRAMA ORIGINAL S{n-1}', n1(orig_a / 1000), 'GWh', ''),
        kpi(f'REAL S{n-1}', n1(real_a_tot / 1000), 'GWh', var_html(pct(real_a_tot, vig_a_tot)), 'vs vigente'),
        kpi(f'PROGRAMA S{n}', n1(P / 1000), 'GWh', var_html(v_real), f'vs real S{n-1}')])
    # nota
    reps = [v for ini, v in vers_n[1:]]
    if reps:
        cambio = P - Po
        nota_rep = (f"Incluye {len(reps)} redespacho{'s' if len(reps)>1 else ''}; "
                    + (f"el programa hidro cambió {cambio/1000:+.1f} GWh." if abs(cambio) > 50 else "el programa hidro no cambió."))
    else:
        nota_rep = "Programa original, sin redespachos."
    nota = (f"{nota_rep} Contra el programa original de la semana {n-1} ({orig_a/1000:.1f} GWh) son "
            f"{abs(P-orig_a)/1000:.1f} GWh {'más' if P>orig_a else 'menos'}; contra lo real de esa semana, {abs(P-real_a_tot)/1000:.1f} GWh {'más' if P>real_a_tot else 'menos'}.")
    if falta: nota += f" Falta el posdespacho de: {', '.join(fdia(d) for d in falta)}."
    ref = [None] * 7
    for i, d in enumerate(dias_n):
        da = d - dt.timedelta(days=7)
        if da in real_a: ref[i] = real_hidro(real_a[da])
    graf = barras_pronostico(dias_n, prog_n, ref, n - 1)
    # centrales que más aportan
    tot_pl = {}
    for d in dias_n:
        src, j = vig_n[d]
        for k, v in src['hidro'].items():
            if k != 'CHIXOY': tot_pl[k] = tot_pl.get(k, 0) + v[j]
    top = sorted(tot_pl.items(), key=lambda x: -x[1])[:4]
    filas = []
    for k, v in top:
        r = sum(real_planta(real_a[d], k) for d in real_a)
        pc = pct(v, r)
        filas.append(dict(n=bonito(k), bar=v, vals=[(n1(v/1000), f'font-weight:600'), (n1(r/1000), f'color:{G2}'),
                                                   (var_html(pc, 19) if pc is not None else '—', '')]))
    t1 = tabla_centrales(filas, [('CENTRAL', 'left', 0), ('', 'left', 14), (f'PROG. S{n}', 'right', 18), (f'REAL S{n-1}', 'right', 18), ('VAR.', 'right', 18)],
                         max(v for k, v in top))
    # política operativa
    ult = vers_n[-1][1]
    def cv_de(cod):
        rr = ult['cv'].get(cod) or base_n['cv'].get(cod) or []
        vals = sorted(set(x[2] for x in rr))
        return vals
    filas_v, fuera = [], []
    for k in base_n['vapor']:
        e = sum(vig_n[d][0]['vapor'].get(k, [0] * 7)[vig_n[d][1]] for d in dias_n)
        cod = VAPOR_CV.get(k)
        cvs = cv_de(cod) if cod else []
        if e <= 0:
            if cvs and cvs[0] > 0: fuera.append((k, cvs[0]))
            continue
        filas_v.append((cvs[0] if cvs else 999, k, e, cvs, ult['pot'].get(k, base_n['pot'].get(k, 0))))
    filas_v.sort()
    e_chx = sum(hidro_dia(*vig_n[d], sin_chx=False) - hidro_dia(*vig_n[d]) for d in dias_n)
    cv_chx = cv_de('CHX-H')
    emax = max([x[2] for x in filas_v] + [e_chx])
    fv = []
    for c, k, e, cvs, pmax in filas_v:
        fv.append(dict(n=NOMBRE_CORTO.get(k, bonito(k)), bar=e, barcol=NAVY,
                       vals=[(n1(e/1000), 'font-weight:600'), (' / '.join(f'{x:.2f}' for x in cvs), ''), (n1(pmax), f'color:{G2}')]))
    fv.append(dict(n='Chixoy (embalse)', col=BLUE, bar=e_chx, barcol=BLUE,
                   vals=[(n1(e_chx/1000), f'font-weight:600;color:{BLUE}'), (' → '.join(f'{x:.2f}' for x in cv_chx), f'color:{BLUE};font-weight:600'),
                         (n1(ult['pot'].get('CHIXOY', 0)), f'color:{G2}')]))
    t2 = tabla_centrales(fv, [('CENTRAL', 'left', 0), ('', 'left', 14), ('GWh', 'right', 18), ('CV US$/MWh', 'right', 18), ('PMÁX MW', 'right', 18)], emax, NAVY)
    notas = []
    if fuera: notas.append('Sin energía programada: ' + ', '.join(NOMBRE_CORTO.get(k, bonito(k)) for k, c in fuera) + '.')
    parc = [f"{NOMBRE_CORTO.get(k, k)} {ult['parcial'][VAPOR_CV[k]][1]:.2f}" for c, k, e, cvs, p in filas_v
            if VAPOR_CV.get(k) in ult['parcial'] and k != 'JAGUAR ENERGY UNIDAD 2']
    if parc: notas.append('CV a carga baja: ' + ', '.join(p.replace('Jaguar Energy U1', 'Jaguar') for p in parc) + '.')
    if len(cv_chx) > 1: notas.append('El valor del agua de Chixoy cambia durante la semana.')
    notas_html = ''.join(f'<div class="mono" style="font-size:17px;color:{G2};line-height:1.4">{esc(t)}</div>' for t in notas)
    body = f"""
<div style="display:flex;gap:28px">{kp}</div>
<div>{sec('PROGRAMA DIARIO S' + str(n) + ' · GWh · marca: real del mismo día de la semana ' + str(n-1))}{graf}
 <div class="mono" style="font-size:18px;color:{G2};line-height:1.4;margin-top:4px">{esc(nota)}</div></div>
<div>{sec('CENTRALES QUE MÁS APORTAN')}{t1}</div>
<div>{sec('POLÍTICA OPERATIVA · VAPOR Y CHIXOY')}{t2}<div style="margin-top:10px">{notas_html}</div></div>"""
    fuente = f"AMM · Programación semanal sem. {n}{' (con redespacho)' if reps else ''} y posdespachos sem. {n-1}"
    html = frame('MERCADO MAYORISTA · PRONÓSTICO HIDRO', title, subtitle, body, fuente, ALTO)
    datos = dict(P=P, Po=Po, orig_a=orig_a, vig_a=vig_a_tot, real_a=real_a_tot, falta=[str(d) for d in falta],
                 archivos=[v['archivo'] for i, v in vers_n], top=top, vapor=[(k, e, cvs) for c, k, e, cvs, p in filas_v], chx=(e_chx, cv_chx))
    return html, datos


# ---------------------------------------------------------------- imagen 2: real vs programado
def build_real_prog(n, carpeta_pds, carpeta_pos):
    vers = archivos_semana(carpeta_pds, n)
    base, dias, vig = programa(vers)
    real = real_semana(carpeta_pos, dias)
    po = [hidro_dia(base, j) for j in range(7)]
    pv = [hidro_dia(*vig[d]) for d in dias]
    rr = [real_hidro(real[d]) if d in real else None for d in dias]
    dias_ok = [i for i, r in enumerate(rr) if r is not None]
    Po, Pv = sum(po), sum(pv)
    Pv_ok = sum(pv[i] for i in dias_ok); R = sum(rr[i] for i in dias_ok)
    v = pct(R, Pv_ok)
    falta = [dias[i] for i in range(7) if rr[i] is None]
    title = (f"Semana {n}: las hidroeléctricas generaron {abs(v):.1f}% {'menos' if v < 0 else 'más'} de lo programado"
             if abs(v) >= 1 else f"Semana {n}: las hidroeléctricas generaron lo programado")
    subtitle = f"Hidroeléctricas sin Chixoy · real vs programa semanal {rango(dias)}, GWh"
    reps = vers[1:]
    kp = ''.join([
        kpi(f'PROGRAMA ORIGINAL', n1(Po / 1000), 'GWh', ''),
        kpi('PROGRAMA VIGENTE', n1(Pv / 1000), 'GWh', var_html(pct(Pv, Po)), 'vs original' if reps else 'sin redespacho'),
        kpi('GENERACIÓN REAL', n1(R / 1000), 'GWh', var_html(v), 'vs vigente')])
    graf = barras_real_prog(dias, pv, rr)
    menor = sum(1 for i in dias_ok if rr[i] < pv[i])
    if reps:
        rtxt = '; '.join(f"redespacho ({v_['archivo'].split('(')[-1].split(')')[0]}) desde el {ini.day} {MESES[ini.month-1]}" for ini, v_ in reps)
        cam = Pv - Po
        nota = (f"Programa vigente = original con {rtxt}: " + (f"el programa hidro cambió {cam/1000:+.1f} GWh. " if abs(cam) >= 50
                else f"el programa hidro casi no cambió ({cam:+,.0f} MWh). "))
    else:
        nota = "Sin redespachos: el programa vigente es el original. "
    nota += f"El real quedó debajo de lo programado {menor} de {len(dias_ok)} días."
    if falta: nota += f" Falta el posdespacho de: {', '.join(fdia(d) for d in falta)}."
    # centrales con mayor desviación
    pl = []
    for k in base['hidro']:
        if k == 'CHIXOY': continue
        p_ = sum(vig[dias[i]][0]['hidro'].get(k, [0] * 7)[vig[dias[i]][1]] for i in dias_ok)
        r_ = sum(real_planta(real[dias[i]], k) for i in dias_ok)
        pl.append((r_ - p_, k, p_, r_))
    top = sorted(pl, key=lambda x: -abs(x[0]))[:6]
    dmax = max(abs(x[0]) for x in top)
    filas = []
    for d_, k, p_, r_ in top:
        pc = pct(r_, p_)
        filas.append(dict(n=bonito(k), bar=abs(d_), barcol=BLUE if d_ >= 0 else '#7C8699',
                          vals=[(n1(p_/1000), f'color:{G2}'), (n1(r_/1000), 'font-weight:600'),
                                (f'<span style="color:{BLUE if d_>=0 else G2};font-weight:600">{d_/1000:+.1f}</span>', ''),
                                (var_html(pc, 19) if pc is not None else '—', '')]))
    t1 = tabla_centrales(filas, [('CENTRAL', 'left', 0), ('', 'left', 14), ('PROG.', 'right', 18), ('REAL', 'right', 18), ('DIF.', 'right', 18), ('VAR.', 'right', 18)], dmax)
    body = f"""
<div style="display:flex;gap:28px">{kp}</div>
<div>{sec('REAL VS PROGRAMADO POR DÍA')}{graf}
 <div class="mono" style="font-size:18px;color:{G2};line-height:1.45;margin-top:10px">{esc(nota)}</div></div>
<div>{sec('CENTRALES CON MAYOR DESVIACIÓN · GWh')}{t1}
 <div class="mono" style="font-size:17px;color:{G2};margin-top:10px">No incluye la generación de Chixoy. Cascadas y unidades como aparecen en el programa semanal.</div></div>"""
    fuente = f"AMM · Programación semanal sem. {n} y posdespachos diarios"
    html = frame('MERCADO MAYORISTA · HIDRO REAL VS PROGRAMADO', title, subtitle, body, fuente, ALTO)
    datos = dict(Po=Po, Pv=Pv, R=R, v=v, falta=[str(d) for d in falta], dias=[(str(dias[i]), pv[i], rr[i]) for i in range(7)],
                 top=[(k, p_, r_) for d_, k, p_, r_ in top], archivos=[x['archivo'] for i, x in vers])
    return html, datos


def main():
    carpeta_pds, carpeta_pos, n, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), Path(sys.argv[4])
    out.mkdir(parents=True, exist_ok=True)
    for nombre, fn, sem in ((f'{n:02d}_pronostico_hidro', build_pronostico, n), (f'{n-1:02d}_hidro_real_vs_prog', build_historial, n - 1)):
        html, datos = fn(sem, carpeta_pds, carpeta_pos)
        hp = out / f'{nombre}.html'; hp.write_text(html, encoding='utf-8')
        asyncio.run(to_png(hp, out / f'{nombre}.png', height=ALTO))
        print(nombre, json.dumps(datos, ensure_ascii=False, default=str))



# ---------------------------------------------------------------- imagen 3: historial real vs programado (formato aprobado S44)
def _semana(carpeta_pds, carpeta_pos, n):
    vers = archivos_semana(carpeta_pds, n)
    base, dias, vig = programa(vers)
    real = real_semana(carpeta_pos, dias)
    o = sum(hidro_dia(base, j) for j in range(7))
    v = sum(hidro_dia(*vig[d]) for d in dias)
    r = sum(real_hidro(real[d]) for d in real)
    return dict(n=n, dias=dias, o=o, v=v, r=r, completo=len(real) == 7, reps=len(vers) - 1,
                base=base, vig=vig, real=real, faltan=[d for d in dias if d not in real])


def _rango_corto(dias):
    a, b = dias[0], dias[-1]
    return f"{a.day}–{b.day} {MESES[b.month-1]}" if a.month == b.month else f"{a.day} {MESES[a.month-1]}–{b.day} {MESES[b.month-1]}"


def build_historial(n, carpeta_pds, carpeta_pos, k=7):
    S = [_semana(carpeta_pds, carpeta_pos, m) for m in range(n - k + 1, n + 1)]
    u = S[-1]
    var = lambda s: (s['r'] / s['o'] - 1) * 100
    vu = var(u)
    title = (f"Semana {n}: las hidros generaron {abs(vu):.0f} % {'más' if vu > 0 else 'menos'} del programa original"
             if abs(vu) >= 0.5 else f"Semana {n}: las hidros generaron lo del programa original")
    subtitle = "Hidroeléctricas sin Chixoy · programado semanal vs. real, GWh"
    # ---- gráfica de pesas
    W, LBL, X0, X1, RH, TOP = 952, 150, 190, 820, 80, 20
    vals = [x for s in S for x in (s['o'], s['v'], s['r'])]
    lo = math.floor(min(vals) / 1000 / 20) * 20; hi = math.ceil(max(vals) / 1000 / 20) * 20
    if hi - lo < 60: hi = lo + 60
    sx = lambda v: X0 + (X1 - X0) * (v / 1000 - lo) / (hi - lo)
    H = TOP + RH * len(S) + 56
    g = []
    for t in range(lo, hi + 1, 20):
        g.append(f'<line x1="{sx(t*1000):.1f}" x2="{sx(t*1000):.1f}" y1="{TOP-10}" y2="{TOP+RH*len(S)}" stroke="{GRID}" stroke-width="1.5"/>')
        g.append(f'<text x="{sx(t*1000):.1f}" y="{TOP+RH*len(S)+36}" text-anchor="middle" font-family="IBM Plex Mono" font-size="19" fill="{G2}">{t}</text>')
    g.append(f'<text x="{X1+40}" y="{TOP+RH*len(S)+36}" font-family="IBM Plex Mono" font-size="16" fill="{G2}">GWh</text>')
    g.append(f'<line x1="{X0-10}" x2="{X1}" y1="{TOP+RH*len(S)}" y2="{TOP+RH*len(S)}" stroke="{NAVY}" stroke-width="2"/>')
    for i, s in enumerate(S):
        y = TOP + RH * i + RH / 2
        ult = i == len(S) - 1
        g.append(f'<text x="0" y="{y-4:.0f}" font-family="Space Grotesk" font-size="24" font-weight="600" fill="{NAVY}">S{s["n"]}</text>')
        g.append(f'<text x="0" y="{y+22:.0f}" font-family="IBM Plex Mono" font-size="16" fill="{G2}">{_rango_corto(s["dias"])}</text>')
        xs = [sx(s['o']), sx(s['v']), sx(s['r'])]
        g.append(f'<line x1="{min(xs):.1f}" x2="{max(xs):.1f}" y1="{y}" y2="{y}" stroke="{GOLD if ult else "#9DBEF8"}" stroke-width="4"/>')
        g.append(f'<circle cx="{xs[0]:.1f}" cy="{y}" r="10" fill="#A3ACBB"/>')
        if s['reps'] and abs(s['v'] - s['o']) > 50:
            g.append(f'<circle cx="{xs[1]:.1f}" cy="{y}" r="10" fill="#fff" stroke="{NAVY}" stroke-width="3"/>')
        g.append(f'<circle cx="{xs[2]:.1f}" cy="{y}" r="11" fill="{GOLD if ult else BLUE}"/>')
        # etiquetas: cada valor junto a su propio punto (afuera del tramo)
        izq = min(xs); der = max(xs)
        if xs[0] <= izq + 1:
            g.append(f'<text x="{xs[0]-16:.1f}" y="{y+7}" text-anchor="end" font-family="IBM Plex Mono" font-size="20" fill="{G2}">{s["o"]/1000:.1f}</text>')
        elif xs[0] >= der - 1:
            g.append(f'<text x="{xs[0]+16:.1f}" y="{y+7}" font-family="IBM Plex Mono" font-size="20" fill="{G2}">{s["o"]/1000:.1f}</text>')
        else:
            g.append(f'<text x="{xs[0]:.1f}" y="{y+34}" text-anchor="middle" font-family="IBM Plex Mono" font-size="18" fill="{G2}">{s["o"]/1000:.1f}</text>')
        fs, fw = (28, 700) if ult else (22, 700)
        if ult:
            g.append(f'<text x="{xs[2]:.1f}" y="{y-20}" text-anchor="middle" font-family="IBM Plex Mono" font-size="28" font-weight="700" fill="{NAVY}">{s["r"]/1000:.1f}</text>')
        elif xs[2] >= der - 1 and abs(xs[2] - xs[0]) > 12:
            g.append(f'<text x="{xs[2]+18:.1f}" y="{y+8}" font-family="IBM Plex Mono" font-size="22" font-weight="700" fill="{NAVY}">{s["r"]/1000:.1f}</text>')
        elif xs[2] <= izq + 1 and abs(xs[2] - xs[0]) > 12:
            g.append(f'<text x="{xs[2]-18:.1f}" y="{y+8}" text-anchor="end" font-family="IBM Plex Mono" font-size="22" font-weight="700" fill="{NAVY}">{s["r"]/1000:.1f}</text>')
        else:
            g.append(f'<text x="{xs[2]:.1f}" y="{y-18}" text-anchor="middle" font-family="IBM Plex Mono" font-size="20" font-weight="700" fill="{NAVY}">{s["r"]/1000:.1f}</text>')
        v_ = var(s); txt = f'{"+" if v_ >= 0 else "−"}{abs(v_):.0f}'
        if ult:
            g.append(f'<rect x="{W-82}" y="{y-21}" width="82" height="42" rx="4" fill="{GOLD}"/>')
            g.append(f'<text x="{W-10}" y="{y+8}" text-anchor="end" font-family="IBM Plex Mono" font-size="23" font-weight="700" fill="{NAVY}">{txt}</text>')
        else:
            g.append(f'<text x="{W-10}" y="{y+8}" text-anchor="end" font-family="IBM Plex Mono" font-size="23" font-weight="600" fill="{BLUE if v_ >= 0 else NAVY}">{txt}</text>')
    leyenda = (f'<div class="mono" style="display:flex;align-items:center;gap:22px;font-size:18px;color:{G2};margin-bottom:4px">'
               f'<span><span style="display:inline-block;width:16px;height:16px;border-radius:50%;background:#A3ACBB;vertical-align:-2px;margin-right:6px"></span>Programado (original)</span>'
               f'<span><span style="display:inline-block;width:14px;height:14px;border-radius:50%;border:3px solid {NAVY};vertical-align:-3px;margin-right:6px"></span>Última reprogramación</span>'
               f'<span style="color:{NAVY};font-weight:600"><span style="display:inline-block;width:16px;height:16px;border-radius:50%;background:{BLUE};vertical-align:-2px;margin-right:6px"></span>Real</span>'
               f'<span style="margin-left:auto">VAR. %</span></div>')
    graf = leyenda + f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(g)}</svg>'
    # ---- nota
    if u['reps'] and abs(u['v'] - u['o']) >= 50:
        n1_ = (f"La reprogramación {'subió' if u['v'] > u['o'] else 'bajó'} el programa de {u['o']/1000:.1f} a {u['v']/1000:.1f} GWh "
               f"y lo real quedó {abs((u['r']/u['v']-1)*100):.0f} % {'por encima' if u['r'] > u['v'] else 'por debajo'}.")
    elif u['reps']:
        n1_ = f"La reprogramación casi no movió el programa ({(u['v']-u['o'])/1000:+.2f} GWh); lo real quedó {abs((u['r']/u['v']-1)*100):.0f} % {'por encima' if u['r'] > u['v'] else 'por debajo'}."
    else:
        n1_ = f"Sin reprogramación; lo real quedó {abs(vu):.0f} % {'por encima' if vu > 0 else 'por debajo'} del programa."
    arriba = sum(1 for s in S[:-1] if s['r'] > s['o'])
    n2_ = f" En las {len(S)-1} semanas anteriores lo real superó al programa original en {arriba}."
    nota = n1_ + n2_ + " VAR. % = real vs. programa original."
    if u['faltan']: nota += f" Faltan posdespachos: {', '.join(fdia(d) for d in u['faltan'])}."
    # ---- centrales con mayor desvío (programa original vs real)
    dias_ok = [d for d in u['dias'] if d in u['real']]
    pl = []
    for k_, serie in u['base']['hidro'].items():
        if k_ == 'CHIXOY': continue
        p_ = sum(serie[u['dias'].index(d)] for d in dias_ok)
        r_ = sum(real_planta(u['real'][d], k_) for d in dias_ok)
        pl.append((r_ - p_, k_, p_, r_))
    top = sorted(pl, key=lambda x: -abs(x[0]))[:6]
    conc = sum(abs(x[0]) for x in top) / sum(abs(x[0]) for x in pl) * 100
    neto = sum(x[0] for x in pl)
    dmax = max(abs(x[0]) for x in top)
    filas = ''
    for d_, k_, p_, r_ in top:
        w = 330 * abs(d_) / dmax
        pc = (r_ / p_ - 1) * 100 if p_ else None
        filas += (f'<tr style="border-top:1px solid {DIV}">'
                  f'<td style="padding:9px 0;font-family:Space Grotesk;font-size:24px;font-weight:500">{esc(bonito(k_))}</td>'
                  f'<td style="padding:9px 0 9px 10px;white-space:nowrap"><span style="display:inline-block;height:20px;width:{w:.0f}px;background:{BLUE if d_ >= 0 else NAVY};vertical-align:-3px"></span>'
                  f'<span style="font-size:21px;font-weight:700;margin-left:10px">{d_/1000:+.2f}</span></td>'
                  f'<td style="text-align:right;font-size:21px;color:{G2};padding-left:10px">{p_/1000:.2f}</td>'
                  f'<td style="text-align:right;font-size:21px;padding-left:18px">{r_/1000:.2f}</td>'
                  f'<td style="text-align:right;font-size:21px;font-weight:600;padding-left:18px;color:{BLUE if (pc or 0) >= 0 else NAVY}">'
                  f'{("+" if pc >= 0 else "−") + format(abs(pc), ".0f") if pc is not None else "—"}</td></tr>')
    th = lambda t, a='left': f'<th style="text-align:{a};font-weight:500;font-size:16px;letter-spacing:.08em;color:{G2};padding-bottom:8px">{t}</th>'
    tabla = (f'<table class="mono" style="width:100%"><tr>{th("CENTRAL")}{th("DESVÍO REAL − PROGRAMADO, GWh")}{th("PROG.", "right")}{th("REAL", "right")}{th("VAR. %", "right")}</tr>{filas}</table>')
    mayor = top[0]
    pie = (f"La mayor desviación es {bonito(mayor[1])} ({mayor[0]/1000:+.1f} GWh); el desvío neto de la semana fue {neto/1000:+.1f} GWh "
           f"contra el programa original. No incluye Chixoy.")
    body = f"""
<div>{graf}<div class="mono" style="font-size:18px;color:{G2};line-height:1.45;margin-top:6px">{esc(nota)}</div></div>
<div><div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:10px">
 <div style="font-family:Space Grotesk;font-size:29px;font-weight:700;color:{NAVY};white-space:nowrap">Centrales con mayor desvío · semana {n}</div>
 <div class="mono" style="font-size:16px;color:{G2};text-align:right;white-space:nowrap">las 6 suman el {conc:.0f} %<br>de las desviaciones</div></div>
 {tabla}
 <div class="mono" style="font-size:17px;color:{G2};margin-top:10px;line-height:1.4">{esc(pie)}</div></div>"""
    html = frame('MERCADO MAYORISTA · PRONÓSTICO HIDRO', title, subtitle, body, 'AMM · Modelo de datos MM GT', ALTO)
    datos = dict(semanas=[(s['n'], round(s['o']), round(s['v']), round(s['r'])) for s in S], top=[(k_, round(p_), round(r_)) for d_, k_, p_, r_ in top],
                 conc=conc, neto=neto, faltan=[str(d) for d in u['faltan']])
    return html, datos


if __name__ == '__main__':
    main()
