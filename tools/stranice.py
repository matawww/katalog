#!/usr/bin/env python3
"""Slaže statične stranice iz data.js, za tražilice i pregled poveznica (WhatsApp, Viber, Facebook):

  p/<šifra>/index.html  stranica proizvoda        p/index.html  popis svih proizvoda
  og/<šifra>.jpg        slika za dijeljenje (600×600, izrađuje se samo kad se slika promijeni)
  sitemap.xml, robots.txt i oznake <!-- og --> u index.html – samo kad je upisana DOMENA

Pokreće ga tools/osvjezi_recom.py; ručno: python3 tools/stranice.py
"""
import html, io, json, os, shutil, subprocess
from concurrent.futures import ThreadPoolExecutor

# Javna adresa kataloga s kosom crtom na kraju, npr. 'https://katalog.primjer.hr/'
DOMENA = 'https://matawww.github.io/katalog/'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LO_MAX = 50  # kao u app.js
e = lambda s: html.escape(str(s if s is not None else ''), quote=True)


def path(*a):
    return os.path.join(ROOT, *a)


def write(rel, text):
    f = path(rel)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    if not os.path.exists(f) or open(f, encoding='utf-8').read() != text:
        with open(f, 'w', encoding='utf-8') as h:
            h.write(text)


def eur(v):
    return ('%.2f' % v).replace('.', ',') + ' €'


def og_images(products):
    """og/<šifra>.jpg; bez Pillowa ili mreže stranica koristi izvornu sliku dobavljača."""
    try:
        from PIL import Image
    except ImportError:
        return
    f = path('og', 'izvori.json')
    src = json.load(open(f)) if os.path.exists(f) else {}
    os.makedirs(path('og'), exist_ok=True)
    codes = {p['c'] for p in products}

    def load(p):
        if not p['i'].startswith('http'):
            return open(path(p['i']), 'rb').read()
        return subprocess.run(['curl', '-sf', '--max-time', '40', '--retry', '2', p['i']], capture_output=True).stdout

    todo = [p for p in products if src.get(p['c']) != p['i'] or not os.path.exists(path('og', p['c'] + '.jpg'))]
    with ThreadPoolExecutor(4) as pool:
        raws = list(pool.map(load, todo))
    for p, raw in zip(todo, raws):
        out = path('og', p['c'] + '.jpg')
        try:
            im = Image.open(io.BytesIO(raw)).convert('RGBA')
        except Exception:
            print('Slika za dijeljenje nije izrađena:', p['c'])
            continue
        im.thumbnail((540, 540))
        bg = Image.new('RGB', (600, 600), 'white')
        bg.paste(im, ((600 - im.width) // 2, (600 - im.height) // 2), im)
        bg.save(out, quality=80, optimize=True)
        src[p['c']] = p['i']
    for c in [c for c in src if c not in codes]:
        del src[c]
        if os.path.exists(path('og', c + '.jpg')):
            os.remove(path('og', c + '.jpg'))
    write('og/izvori.json', json.dumps(src, ensure_ascii=False, indent=0, sort_keys=True) + '\n')


def og_tags(title, desc, url, image, kind):
    t = [('og:type', kind), ('og:site_name', 'MTHtech'), ('og:locale', 'hr_HR'), ('og:title', title), ('og:description', desc)]
    if image:
        t.append(('og:image', image))
    if DOMENA:
        t.append(('og:url', DOMENA + url))
    out = ''.join('<meta property="%s" content="%s">\n' % (a, e(b)) for a, b in t)
    if DOMENA:
        out += '<link rel="canonical" href="%s">\n' % e(DOMENA + url)
    return out


def page(title, desc, url, head, body, up):
    return '''<!DOCTYPE html>
<html lang="hr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>%(t)s</title>
<meta name="description" content="%(d)s">
<meta name="theme-color" content="#1B2430">
%(h)s<link rel="icon" href="%(up)sassets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="%(up)sds/styles.css">
<link rel="stylesheet" href="%(up)sapp.css">
</head>
<body>
<header class="nav"><div class="nav-in" style="justify-content:space-between;flex-wrap:nowrap">
<a class="brand" href="%(up)s" aria-label="MTHtech – početna"><img src="%(up)sassets/logo-reverse.svg" alt="MTHtech"></a>
<a class="btn btn-lime" href="%(up)s">Cijeli katalog</a>
</div></header>
<main class="wrap" style="width:100%%;flex:1">
%(b)s
</main>
<footer class="foot"><div class="foot-in">
<img src="%(up)sassets/logo-reverse.svg" alt="MTHtech" class="foot-logo">
<div><div class="lbl">Kontakt</div><a href="tel:+385914747227">+385 91 474 7227</a><br><a href="mailto:info@mthtech.hr">info@mthtech.hr</a></div>
<div><div class="lbl">Adresa</div>Milana Miholjevića 9<br>44250 Petrinja, Hrvatska</div>
<div><div class="lbl">Katalog</div><a href="%(up)sp/">Popis svih proizvoda</a></div>
</div><div class="foot-l">MTHtech d.o.o. · OIB 87902493416<br>Oslobođeno plaćanja PDV-a temeljem odredbe čl. 90. st. 1. Zakona o porezu na dodanu vrijednost.</div></footer>
</body>
</html>
''' % {'t': e(title), 'd': e(desc), 'h': head, 'b': body, 'up': up}


def product(p, cat, near):
    up, url = '../../', 'p/%s/' % p['c']
    mat = '' if p['m'] == '—' else p['m']
    title = '%s – %s s laserskim graviranjem | MTHtech' % (p['n'], p['d'][:1].lower() + p['d'][1:])
    desc = '%s%s, šifra %s.%s Graviranje logotipa uključeno je u cijenu.' % (
        p['d'], ' (%s)' % mat if mat else '', p['c'], ' %s po komadu.' % eur(p['pr']) if p.get('pr') is not None else '')
    local = os.path.exists(path('og', p['c'] + '.jpg'))
    image = DOMENA + 'og/%s.jpg' % p['c'] if DOMENA and local else p['i'] if p['i'].startswith('http') else ''
    head = og_tags(p['n'] + ' – ' + p['d'], desc, url, image, 'product')
    if p.get('pr') is not None:
        ld = {'@context': 'https://schema.org', '@type': 'Product', 'name': p['n'], 'sku': p['c'], 'description': desc,
              'category': cat['name'],
              'offers': {'@type': 'Offer', 'price': '%.2f' % p['pr'], 'priceCurrency': 'EUR',
                         'availability': 'https://schema.org/' + ('OutOfStock' if p.get('na') else 'InStock')}}
        if image:
            ld['image'] = image
        if mat:
            ld['material'] = mat
        if DOMENA:
            ld['offers']['url'] = DOMENA + url
        head += '<script type="application/ld+json">%s</script>\n' % json.dumps(ld, ensure_ascii=False).replace('</', '<\\/')
    lo = ''
    if p.get('lo'):
        lo = '<div class="lo">%s</div>' % ('Dostupno odmah: <b>%d kom</b>' % p['lo'] if p['lo'] < LO_MAX else '<span class="lo-ok">Na stanju</span>')
    cols = [c for c in p.get('col', []) if len(c) < 4 or c[3]]
    img = p['i'] if p['i'].startswith('http') else up + p['i']
    body = '''<nav class="pg-crumb" aria-label="Putanja"><a href="%(up)s">Katalog</a> / <a href="%(up)s#/k/%(cid)s">%(cat)s</a> / %(n)s</nav>
<article class="pg"><div class="pg-img%(nac)s"><img src="%(img)s" alt="%(alt)s" width="480" height="480"></div>
<div class="d-bd"><div class="eyebrow">%(cat)s</div><div><h1>%(n)s</h1><div class="code" style="margin-top:8px">Šifra %(c)s</div></div>
%(pr)s%(lo)s<p style="font:400 16px/1.5 var(--font-sans);color:var(--ink-700)">%(d)s</p>
%(na)s<a class="btn btn-lime btn-lg" href="%(up)s#/p/%(c)s">%(cta)s</a>
<dl>%(dl)s</dl>
%(s)s</div></article>
<section class="pg-more"><h2>Slični proizvodi</h2><ul>%(near)s</ul></section>''' % {
        'up': up, 'cid': cat['id'], 'cat': e(cat['name']), 'n': e(p['n']), 'c': e(p['c']), 'd': e(p['d']), 'img': e(img),
        'alt': e(p['n'] + ', ' + p['d'][:1].lower() + p['d'][1:]), 'nac': ' na' if p.get('na') else '', 'lo': lo,
        'pr': '<div class="price price-lg"><b>%s</b><span>po komadu, usluga laserskog graviranja logotipa uključena je u cijenu</span></div>' % eur(p['pr']) if p.get('pr') is not None else '',
        'na': '<div class="d-na"><b>Nedostupno</b>Proizvod trenutno nije na zalihi. Ponovno će biti dostupan kad dobavljač napuni zalihe.</div>' if p.get('na') else '',
        'cta': 'Otvori u katalogu' if p.get('na') else 'Odaberi boju i količinu' if len(cols) > 1 else 'Odaberi količinu',
        'dl': ''.join('<dt>%s</dt><dd>%s</dd>' % (a, e(b)) for a, b in [('Materijal', mat), ('Dimenzije', p['dim']),
                      ('Boje', ', '.join(c[0] for c in cols)), ('Laser', ', '.join(p['l']))] if b),
        's': '<div class="d-sg"><span class="eyebrow">Prijedlog personalizacije</span>%s</div>' % e(p['s']) if p.get('s') else '',
        'near': ''.join('<li><a href="../%s/">%s</a> – %s</li>' % (e(q['c']), e(q['n']), e(q['d'])) for q in near)}
    return page(title, desc, url, head, body, up)


def generate(kat):
    products = [p for c in kat['cats'] for p in c['products']]
    og_images(products)
    for c in kat['cats']:
        ps = c['products']
        for i, p in enumerate(ps):
            write('p/%s/index.html' % p['c'], product(p, c, [ps[(i + k) % len(ps)] for k in range(1, 7)]))
    codes = {p['c'] for p in products}
    for d in os.listdir(path('p')):
        if os.path.isdir(path('p', d)) and d not in codes:
            shutil.rmtree(path('p', d))
    title, desc = 'Popis svih proizvoda | MTHtech', 'Svi promotivni proizvodi za lasersko graviranje, po kategorijama.'
    body = '<nav class="pg-crumb"><a href="../">Katalog</a> / Popis svih proizvoda</nav><section class="pg-list"><h1 style="font:700 34px/1.1 var(--font-display)">Svi proizvodi</h1>' + ''.join(
        '<h2>%s</h2><ul>%s</ul>' % (e(c['name']), ''.join('<li><a href="%s/">%s</a> – %s</li>' % (e(p['c']), e(p['n']), e(p['d'])) for p in c['products'])) for c in kat['cats']) + '</section>'
    write('p/index.html', page(title, desc, 'p/', og_tags(title, desc, 'p/', '', 'website'), body, '../'))
    t = open(path('index.html'), encoding='utf-8').read()
    a, b = '<!-- og -->\n', '<!-- /og -->'
    tags = og_tags('MTHtech – Katalog za lasersko graviranje', 'Promotivni proizvodi s vašim logotipom, trajno ugraviranim. Graviranje je uključeno u cijenu.',
                   '', DOMENA + 'assets/dijeljenje.jpg' if DOMENA else '', 'website')
    write('index.html', t[:t.index(a) + len(a)] + tags + t[t.index(b):])
    if DOMENA:
        write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(
            '<url><loc>%s</loc></url>\n' % e(DOMENA + u) for u in ['', 'p/'] + ['p/%s/' % p['c'] for p in products]) + '</urlset>\n')
        # robots.txt vrijedi samo u korijenu domene, ne u podmapi kao na GitHub Pages
        if DOMENA.count('/') == 3:
            write('robots.txt', 'User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n' % DOMENA)


if __name__ == '__main__':
    src = open(path('data.js'), encoding='utf-8').read()
    generate(json.loads(src[src.index('=') + 1:].strip().rstrip(';')))
