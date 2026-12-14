"""Genera els papers de Preu Final: paperets de claus (B/N) i un PDF per examen (evidència).
Ús: python3 papers.py alumnes.json respostes.json sortida/
alumnes.json: [{"key","nom","grup","color"}]; respostes.json: files del full (amb capçalera).
"""
NIVELL={"Taronja":"Fàcil (taronja)","Verd":"Normal (verd)","Blau":"Dislèxia (blau)","Lila":"Repte (lila)"}
import json, sys, os, re, html, asyncio, datetime
from playwright.async_api import async_playwright

F = 'file:///home/claude/tests/node_modules/@fontsource/'
FONTS = f'''
@font-face{{font-family:Lato;font-weight:400;src:url({F}lato/files/lato-latin-400-normal.woff2)}}
@font-face{{font-family:Lato;font-weight:700;src:url({F}lato/files/lato-latin-700-normal.woff2)}}
@font-face{{font-family:Lato;font-weight:900;src:url({F}lato/files/lato-latin-900-normal.woff2)}}
@font-face{{font-family:Chakra;font-weight:600;src:url({F}chakra-petch/files/chakra-petch-latin-600-normal.woff2)}}
@font-face{{font-family:Chakra;font-weight:700;src:url({F}chakra-petch/files/chakra-petch-latin-700-normal.woff2)}}
'''
TITLE = "Preu Final · Examen de descomptes, descomptes encadenats i fraccions"
E = html.escape


def first_response(rows, key, test=False):
    hdr, data = rows[0], rows[1:]
    rs = [dict(zip(hdr, r)) for r in data if r[1].strip().upper() == key]
    def ts(r):
        d, t = r['Marca de temps'].split(' ')
        dd, mm, yy = d.split('/'); h = [int(x) for x in t.split(':')]
        return datetime.datetime(int(yy), int(mm), int(dd), *h)
    rs.sort(key=ts, reverse=test)
    return (rs[0], len(rs)) if rs else (None, 0)


def parse_detall(d):
    head, qs = '', []
    for line in d.split('\n'):
        if line.startswith('#'):
            head = line[1:]
        elif line.strip():
            p = (line.split('|') + [''] * 8)[:8]
            qs.append(dict(n=p[0], bloc=p[1], text=p[2], resp=p[3], pista=p[4], sortida=p[5], punts=p[6], ok=p[7]))
    return head, qs


def resp_html(s):
    if s.startswith('No respost'):
        return f'<span class="nr">{E(s)}</span>'
    out = []
    for part in s.split(' · '):
        m = re.match(r'^(1r|2n|3r): (.*) ([✓✗])$', part)
        if m:
            good = m.group(3) == '✓'
            out.append(f'<span class="at {"g" if good else "b"}"><i>{m.group(1)}</i> {E(m.group(2))} <b>{"✓" if good else "✗"}</b></span>')
        else:
            out.append(f'<span class="nr">{E(part)}</span>')
    return ''.join(out)


def exam_html(al, r, nenv):
    head, qs = parse_detall(r.get('Detall', '') or '')
    bl = r['Blocs'].split(' · ')
    blocs = ' · '.join(f'{n} {v}' for n, v in zip(['Descomptes', 'Encadenats', 'Fraccions'], bl))
    rows, cur = [], None
    for q in qs:
        if q['bloc'] != cur:
            cur = q['bloc']; rows.append(f'<tr class="bh"><td colspan="6">{E(cur)}</td></tr>')
        text = q['text']; opts = ''
        if ' Opcions: ' in text:
            text, o = text.split(' Opcions: ', 1)
            opts = '<div class="opts">Opcions: ' + ' · '.join(E(x) for x in o.split(' / ')) + '</div>'
        flags = []
        if q['pista'] == 'Sí': flags.append('Pista (−0,25)')
        if q['sortida'] == 'Sí': flags.append('Ha sortit de l\'examen (0)')
        rows.append(f'<tr><td class="n">{E(q["n"])}</td><td>{E(text)}{opts}</td><td>{resp_html(q["resp"])}'
                    f'{"<div class=fl>" + " · ".join(flags) + "</div>" if flags else ""}</td><td class="c">{E(q["ok"])}</td><td class="p">{E(q["punts"])}</td></tr>')
    if not qs:
        rows.append('<tr><td colspan="6"><i>Aquest enviament no té el detall de les preguntes.</i></td></tr>')
    timeout = 'temps esgotat' in r['Mode']
    nota = r['Nota (sobre 10)']
    return f'''<section class="ex">
<header><div class="k">Mates 2n ESO · Institut L'Estatut · Curs 2026-27</div><h1>{E(TITLE)}</h1></header>
<div class="top"><div class="who">
<div><span>Alumne</span><b>{E(al["nom"])}</b></div><div><span>Grup</span><b>{E(al["grup"])}</b></div>
<div><span>Nivell</span><b>{E(NIVELL.get(al["color"],al["color"]))}</b></div><div><span>Clau</span><b>{E(al["key"])}</b></div>
<div class="w"><span>Realització</span><b>{E(head or r["Marca de temps"])}</b></div>
<div class="w"><span>Punts per bloc</span><b>{E(blocs)}</b></div>
</div><div class="nota"><span>Nota</span><b>{E(nota)}</b><small>sobre 10</small>{'<em>Temps esgotat</em>' if timeout else ''}</div></div>
<table class="q"><thead><tr><th>#</th><th>Pregunta (tal com la va veure l'alumne)</th><th>Respostes de l'alumne</th><th>Resposta correcta</th><th>Punts</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<div class="foot"><p><b>Com es puntua:</b> cada pregunta val 1 punt si s'encerta a la primera, 0,5 a la segona i 0,25 a la tercera; demanar la pista resta 0,25; si l'alumne surt de la pàgina de l'examen amb la pregunta oberta, aquella pregunta val 0. Nota = punts obtinguts ÷ nombre de preguntes × 10.</p>
<p><b>Registre:</b> enviament automàtic del {E(r["Marca de temps"])} · codi de comprovació <b>{E(r["Codi"])}</b> · comprovació del codi: <b>{E(r.get("Comprovació",""))}</b>{f' · enviaments d’aquesta clau: {nenv} (compta el primer)' if nenv > 1 else ''}.</p></div>
</section>'''


CSS = FONTS + '''
@page{size:A4;margin:12mm 13mm 14mm}
*{box-sizing:border-box}body{margin:0;font:9.4pt/1.35 Lato,'DejaVu Sans',sans-serif;color:#1d2230}
.ex{break-after:page}.ex:last-child{break-after:auto}
header{border-left:6px solid #226E93;padding:1mm 0 1mm 4mm;margin-bottom:3mm}
header .k{font:700 7.5pt Chakra;letter-spacing:.1em;color:#226E93;text-transform:uppercase}
header h1{font:700 13.5pt/1.15 Chakra;margin:.5mm 0 0}
.top{display:flex;gap:4mm;margin-bottom:3mm}
.who{flex:1;display:grid;grid-template-columns:2.2fr 1.2fr 1fr 1fr;gap:1.6mm 4mm;border:1px solid #cfd5dd;border-radius:2mm;padding:2.5mm 3.5mm}
.who div{display:flex;flex-direction:column}.who .w{grid-column:span 2}
.who span{font-size:7pt;color:#667;text-transform:uppercase;letter-spacing:.06em}.who b{font-size:10pt}
.nota{width:32mm;border:2px solid #1d2230;border-radius:2mm;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:2mm}
.nota span{font-size:7pt;text-transform:uppercase;letter-spacing:.08em;color:#555}.nota b{font:700 24pt/1 Chakra}.nota small{font-size:7.5pt;color:#555}
.nota em{font-style:normal;font-weight:700;font-size:7.5pt;margin-top:1mm;border:1px solid #1d2230;padding:.3mm 1.5mm;border-radius:1mm}
table.q{width:100%;border-collapse:collapse}
table.q th{font-size:7.5pt;text-transform:uppercase;letter-spacing:.05em;text-align:left;border-bottom:1.5px solid #1d2230;padding:1.2mm 1.5mm}
table.q td{border-bottom:1px solid #dde2e8;padding:1.4mm 1.5mm;vertical-align:top}
table.q tr{break-inside:avoid}
td.n{width:6mm;font-weight:700}td.c{width:27mm}td.p{width:11mm;text-align:center;font-weight:700}
table.q th:nth-child(3),table.q td:nth-child(3){width:46mm}
tr.bh td{font:700 9pt Chakra;background:#eef1f4;border-bottom:1px solid #cfd5dd;padding:1mm 1.5mm}
.opts{font-size:8pt;color:#555;margin-top:.6mm}
.at{display:inline-block;margin:0 1.2mm .6mm 0;padding:.2mm 1.4mm;border-radius:1mm;border:1px solid #bbb;white-space:nowrap}
.at i{font-style:normal;font-size:7pt;color:#666}.at.g{border-color:#1d2230;font-weight:700}.at.b{border-style:dashed;color:#444}
.nr{font-style:italic;color:#555}.fl{font-size:7.5pt;font-weight:700;margin-top:.6mm}
.foot{margin-top:3mm;font-size:7.6pt;color:#444;border-top:1px solid #cfd5dd;padding-top:1.5mm}.foot p{margin:.6mm 0}
'''

SLIP_CSS = FONTS + '''
@page{size:A4;margin:8mm}
*{box-sizing:border-box}body{margin:0;font:10pt Lato,sans-serif;color:#000}
.pg{display:grid;grid-template-columns:1fr 1fr;grid-auto-rows:55mm;break-after:page}.pg:last-child{break-after:auto}
.s{border:1px dashed #777;padding:5mm 6mm;display:flex;flex-direction:column;justify-content:space-between}
.s .t{display:flex;justify-content:space-between;align-items:baseline;gap:3mm}
.s .nm{font:700 11.5pt/1.2 Lato}.s .g{font-size:9pt;white-space:nowrap}
.s .kl{font-size:8pt;text-transform:uppercase;letter-spacing:.12em;margin-bottom:1mm}
.s .key{font:700 30pt/1 Chakra;letter-spacing:.32em}
.s .i{font-size:8.5pt;line-height:1.3}
.s.prof{border:2.5px solid #000}.s.prof .key{font-size:24pt;letter-spacing:.12em}
h2{font:700 12pt Chakra;margin:0 0 3mm;grid-column:1/-1}
'''


def slip(a):
    if a.get('prof'):
        return f'''<div class="s prof"><div class="t"><span class="nm">{E(a["nom"])}</span><span class="g">{E(a["grup"])}</span></div>
<div><div class="kl">Paraula de la pissarra (per mostrar la nota)</div><div class="key">{E(a["paraula"])}</div></div>
<div class="i">Clau del professor per provar l'examen d'aquest grup: <b>{E(a["key"])}</b>. La paraula només funciona amb les claus d'aquest grup. Escriu-la a la pissarra quan vulguis que vegin la nota.</div></div>'''
    return f'''<div class="s"><div class="t"><span class="nm">{E(a["nom"])}</span><span class="g">{E(a["grup"])}</span></div>
<div><div class="kl">La teva clau</div><div class="key">{E(a["key"])}</div></div>
<div class="i">Obre <b>mates-estatut.github.io/pf</b> (o Preu Final al Classroom) i escriu aquesta clau. És personal: no la deixis a ningú.</div></div>'''


def slips_html(als, grup):
    pages, per = [], 10
    for i in range(0, len(als), per):
        cells = ''.join(slip(a) for a in als[i:i+per])
        pages.append(f'<div class="pg">{cells}</div>')
    return f'<!DOCTYPE html><html lang="ca"><head><meta charset="utf-8"><style>{SLIP_CSS}</style></head><body>{"".join(pages)}</body></html>'


async def to_pdf(b, html_s, path, footer=None):
    pg = await b.new_page(); tmp = path + '.html'
    open(tmp, 'w').write(html_s); await pg.goto('file://' + tmp); await pg.wait_for_timeout(400)
    opts = dict(path=path, format='A4', print_background=True)
    if footer:
        opts.update(display_header_footer=True, header_template='<span></span>', footer_template=footer,
                    margin={'top': '12mm', 'bottom': '14mm', 'left': '13mm', 'right': '13mm'})
    await pg.pdf(**opts); await pg.close(); os.remove(tmp)


async def main(alf, rf, out):
    als, rows = json.load(open(alf)), json.load(open(rf)); os.makedirs(out, exist_ok=True)
    gen = datetime.datetime.now().strftime('%d/%m/%Y %H:%M')
    foot = ('<div style="font:7px Lato,sans-serif;color:#777;width:100%;display:flex;justify-content:space-between;padding:0 13mm">'
            f'<span>Document generat el {gen} a partir del registre automàtic de l\'examen</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')
    made = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome')
        for g in sorted(set(a['grup'] for a in als)):
            ga = sorted([a for a in als if a['grup'] == g], key=lambda a: (not a.get('prof'), a['nom']))
            await to_pdf(b, slips_html(ga, g), f'{out}/Paperets {g}.pdf'); made.append(f'Paperets {g}.pdf')
            secs = []
            for a in ga:
                if a.get('prof'): continue
                r, n = first_response(rows, a['key'], test=g == 'PROVA')
                if not r: continue
                sec = exam_html(a, r, n); secs.append(sec)
                doc = f'<!DOCTYPE html><html lang="ca"><head><meta charset="utf-8"><style>{CSS}</style></head><body>{sec}</body></html>'
                fn = f'{g} - {a["nom"].replace(" (prova)", "")}.pdf'
                await to_pdf(b, doc, f'{out}/{fn}', foot); made.append(fn)
            if secs:
                doc = f'<!DOCTYPE html><html lang="ca"><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(secs)}</body></html>'
                await to_pdf(b, doc, f'{out}/Exàmens {g} - tots.pdf', foot); made.append(f'Exàmens {g} - tots.pdf')
        await b.close()
    print('\n'.join(made))

if __name__ == '__main__':
    asyncio.run(main(*sys.argv[1:4]))
