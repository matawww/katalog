#!/usr/bin/env python3
"""Osvježava data.js podacima iz Recom API-ja (https://recom.hr/api/v1).

Za svaki proizvod s poljem "rid" (ID proizvoda u Recomu) dohvaća detalje i upisuje:
  - na:  1 ako nijedna relevantna varijanta nije dostupna (ni za narudžbu, ni odmah)
  - g:   slike proizvoda (varijante) za galeriju
  - col: [naziv, boja, [slike], dostupno 1/0, (komada odmah)] – slike i dostupnost po boji
  - b:   nazivi boja proizvoda koji nema izbor boje (samo za filtar)
  - lo:  broj komada „Dostupno odmah” kad za narudžbu nema ništa (varijanta se tada računa
         kao dostupna); stranica ispod 50 kom prikazuje broj crveno, a od 50 naviše „Na stanju”
Ručno uređena polja (naziv, opis, cijena, laser, prijedlog personalizacije …) se ne diraju.

Pokretanje (iz korijena repozitorija):
  RECOM_API_KEY=... python3 tools/osvjezi_recom.py
  python3 tools/osvjezi_recom.py --cache mapa   # čita detalje iz mape <id>.json umjesto s API-ja
Kad API za varijantu ne vrati slike, skripta provjerava postoje li slike po standardnom nazivu
na apiv2.promosolution.services (npr. 4113710_001.webp).
Nabavne cijene (price_vp) NE spremaju se u repozitorij jer je javan: skripta ih drži u datoteci
izvan njega (~/.recom-nabavne-cijene.json ili RECOM_CIJENE) i ispisuje što se promijenilo od
zadnjeg pokretanja. Prodajne cijene ne mijenja.
Na kraju ponovno slaže stranice proizvoda (tools/stranice.py).
Ključ se šalje kao "Authorization: Bearer <ključ>". Zahtjevi idu preko curla jer Cloudflare
ispred recom.hr odbija Pythonov HTTP klijent.
"""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

import stranice

API = 'https://recom.hr/api/v1/products/'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data.js')
# nazivi boja u katalogu koji se razlikuju od Recomovih
CIJENE = os.path.realpath(os.environ.get('RECOM_CIJENE') or os.path.expanduser('~/.recom-nabavne-cijene.json'))
ALIAS = {'orah': 'smeđa', 'ružičasta': 'ružičasto'}


def fetch(rid):
    cmd = ['curl', '-s', '--max-time', '60', '-H', 'Accept: application/json', '-w', '\n%{http_code}']
    key = os.environ.get('RECOM_API_KEY')
    if key:
        cmd += ['-H', 'Authorization: Bearer ' + key]
    for attempt in range(5):
        out = subprocess.run(cmd + [API + str(rid)], capture_output=True, text=True).stdout
        body, _, code = out.rpartition('\n')
        if code == '200':
            d = json.loads(body)
            return d.get('data', d)
        if code == '404':
            return None
        time.sleep(5 * (attempt + 1))
    raise RuntimeError('Recom API ne odgovara za proizvod %s (zadnji status %s)' % (rid, code))


def norm(s):
    s = (s or '').strip().lower()
    return ALIAS.get(s, s)


def relevant(p, variants):
    if p.get('sku'):
        return [v for v in variants if v['sku'] in p['sku']]
    if p['c'].count('.') == 2:
        return [v for v in variants if v['sku'] == p['c']]
    return [v for v in variants if v['sku'].startswith(p['c'] + '.')]


IMG = 'https://apiv2.promosolution.services/content/ModelItem/%s_%03d.webp'


def probe(urls):
    """HTTP status svake adrese; jedan curl za sve, da se veza ne otvara iznova."""
    cmd = ['curl', '-s', '-I', '--max-time', '30', '-w', '%{http_code}\n']
    for u in urls:
        cmd += ['-o', '/dev/null', u]
    return subprocess.run(cmd, capture_output=True, text=True).stdout.split()


def images(v):
    """Slike varijante; kad ih API ne vrati, provjeri slike po standardnom nazivu (šifra bez točaka)."""
    if v.get('images'):
        return v['images']
    if 'probed' not in v:
        urls = [IMG % (v['sku'].replace('.', ''), i) for i in range(1, 7)]
        for attempt in range(3):
            codes = probe(urls)
            if len(codes) == len(urls) and all(c in ('200', '404') for c in codes):
                break
            time.sleep(2)
        n = 0
        while n < len(codes) and codes[n] == '200':
            n += 1
        v['probed'] = urls[:n]
    return v['probed']


MIN_ODMAH = 0  # varijanta bez narudžbi računa se kao dostupna ako je „Dostupno odmah” veće od ovoga


def for_order(v):
    return (v.get('available_for_order') or 0) > 0


def now_only(v):
    """Nema ništa za narudžbu, ali ima komada dostupnih odmah."""
    return not for_order(v) and (v.get('stock_value') or 0) > MIN_ODMAH


def avail(v):
    return for_order(v) or now_only(v)


def update(p, d):
    vs = relevant(p, d['variants']) or d['variants']
    byname = {norm(v['attributes'][0]['value']): v for v in vs if v['attributes']}
    used = vs
    if p.get('col'):
        p.pop('b', None)
        matched = []
        for i, c in enumerate(p['col']):
            v = byname.get(norm(c[0]))
            if v is None and len(p['col']) == 1 and len(vs) == 1:
                v = vs[0]
            if v is None:
                p['col'][i] = c[:2]
                continue
            matched.append(v)
            p['col'][i] = [c[0], c[1], images(v), 1 if avail(v) else 0]
            if now_only(v):
                p['col'][i].append(v['stock_value'])
        if matched:
            used = matched
    else:
        b = sorted({v['attributes'][0]['value'] for v in vs if v['attributes']})
        if b:
            p['b'] = b
    first = next((v for v in used if avail(v) and images(v)), None) or next((v for v in used if images(v)), None)
    if first:
        p['g'] = images(first)
    else:
        p.pop('g', None)
    if any(avail(v) for v in used):
        p.pop('na', None)
    else:
        p['na'] = 1
    # samo „Dostupno odmah”: broj komada (prikazuje se crveno)
    if not any(for_order(v) for v in used) and any(now_only(v) for v in used):
        p['lo'] = sum(v['stock_value'] for v in used if now_only(v))
    else:
        p.pop('lo', None)


def purchase(p, d):
    """Nabavne cijene relevantnih varijanti: {šifra: cijena}."""
    vs = relevant(p, d['variants']) or d['variants']
    return {v['sku']: round(float(v['price_vp']), 4) for v in vs if v.get('price_vp') is not None}


def eur(x):
    return ('%.2f' % x).replace('.', ',') + ' €'


def compare_prices(new, info):
    """Ispiši promjene nabavnih cijena od zadnjeg pokretanja pa spremi nove (izvan repozitorija)."""
    if os.path.commonpath([CIJENE, os.path.realpath(ROOT)]) == os.path.realpath(ROOT):
        raise RuntimeError('Nabavne cijene ne smiju se spremati u repozitorij: ' + CIJENE)
    old = json.load(open(CIJENE)) if os.path.exists(CIJENE) else None
    if old is None:
        print('NABAVNE CIJENE: nema prethodnih podataka, spremljeno početno stanje (%d šifri)' % len(new))
        old = {}
    groups = {}
    for sku, v in new.items():
        if sku in old and abs(old[sku] - v) >= 0.005:
            groups.setdefault((info[sku], old[sku], v), []).append(sku)
    for (name, a, b), skus in groups.items():
        print('NABAVNA CIJENA: %s [%s]: %s -> %s%s' % (name, ', '.join(skus), eur(a), eur(b),
              ' (%+.1f %%)' % ((b - a) / a * 100) if a else ''))
    if old and not groups:
        print('Nabavne cijene nepromijenjene.')
    old.update(new)
    with open(CIJENE, 'w') as f:
        json.dump(old, f)
    os.chmod(CIJENE, 0o600)


def main():
    prices, info = {}, {}
    cache = None
    if '--cache' in sys.argv:
        cache = sys.argv[sys.argv.index('--cache') + 1]
    src = open(DATA, encoding='utf-8').read()
    pre = src[:src.index('=') + 1]
    kat = json.loads(src[len(pre):].strip().rstrip(';'))
    missing, na, n = [], [], 0

    def work(p):
        if cache:
            f = os.path.join(cache, '%s.json' % p['rid'])
            d = json.load(open(f)) if os.path.exists(f) else None
            d = d.get('data', d) if d else None
        else:
            d = fetch(p['rid'])
        if d is not None:
            for v in relevant(p, d['variants']) or d['variants']:
                images(v)  # spora provjera slika, zato paralelno
        return d

    todo = [p for c in kat['cats'] for p in c['products'] if 'rid' in p]
    with ThreadPoolExecutor(5) as pool:
        for p, d in zip(todo, pool.map(work, todo)):
            n += 1
            if d is None:
                missing.append('%s (%s)' % (p['n'], p['c']))
                continue
            update(p, d)
            for sku, v in purchase(p, d).items():
                prices[sku] = v
                info[sku] = '%s (%s), prodajna %s' % (p['n'], p['c'], eur(p['pr']) if p.get('pr') is not None else '—')
            if p.get('na'):
                na.append('%s (%s)' % (p['n'], p['c']))
    with open(DATA, 'w', encoding='utf-8') as f:
        f.write(pre + json.dumps(kat, ensure_ascii=False, separators=(',', ':')) + ';\n')
    stranice.generate(kat)
    print('Osvježeno proizvoda: %d, nedostupno: %d' % (n, len(na)))
    if na:
        print('Nedostupno:', ', '.join(na))
    if missing:
        print('NEMA U RECOMU (provjeriti i izbaciti):', ', '.join(missing))
    compare_prices(prices, info)


if __name__ == '__main__':
    main()
