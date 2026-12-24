# MTHtech katalog – lasersko graviranje

Web katalog: https://katalog.mthtech.hr/

- `index.html`, `app.css`, `app.js` – web stranica (kategorije, pretraga, odabir proizvoda, upit za cijenu)
- `data.js` – podaci o proizvodima (368 proizvoda, 9 kategorija)
- `p/`, `og/` – stranice proizvoda i slike za dijeljenje; slaže ih `tools/stranice.py`, ne uređuju se ručno
- `assets/gravure/` – radovi na početnoj (`NN.webp` cijeli predmet, `NN-izbliza.webp` gravura); popis je u `app.js` (`GRAVURE`)
- `ds/` – MTHtech design system (fontovi i tokeni)

Upit: kupac klikom označi proizvode, odabir se pamti u pregledniku. U panelu „Upit” upiše podatke
i pošalje e-mailom (otvara mail aplikaciju, adresa info@mthtech.hr) ili kopira tekst upita i pošalje porukom.

Objava: Cloudflare Pages, grana `main`, bez naredbe za izgradnju. `_redirects` zatvara pristup skriptama i uputama.
Slike proizvoda učitavaju se s weba dobavljača, pa je potrebna internetska veza.

## Dostupnost i slike iz Recoma

`tools/osvjezi_recom.py` za svaki proizvod (polje `rid` = ID proizvoda u Recomu) dohvaća
podatke iz Recom API-ja i osvježava dostupnost (`na`), slike (`g`) te slike i dostupnost
po bojama (`col`). Ručno uređena polja (naziv, opis, cijena, laser, prijedlog) ne mijenja.

```
RECOM_API_KEY=... python3 tools/osvjezi_recom.py
```

Nedostupni proizvodi prikazuju se sivo s oznakom „Nedostupno” i ne mogu se dodati u upit.
Proizvod ili boja bez „Dostupno za narudžbe”, ali s komadima „Dostupno odmah”, računa se kao dostupan
(polje `lo`, u bojama 5. element): ispod 50 komada crveno piše broj komada, od 50 naviše „Na stanju”.

Na kraju skripta ispisuje i promjene **nabavnih** cijena. Repozitorij je javan, pa se nabavne cijene nikad ne
spremaju u njega, nego u `~/.recom-nabavne-cijene.json`. Prodajne cijene mijenjaju se samo ručno.

## Stranice proizvoda

Svaki proizvod ima stranicu `p/<šifra>/` s opisom, cijenom i slikom, za tražilice i pregled poveznice u WhatsAppu.
Javna adresa kataloga upisana je u `DOMENA` u `tools/stranice.py`; iz nje nastaju `sitemap.xml` i oznake s punom
adresom. Ako se katalog preseli, ondje je treba promijeniti. Ručno slaganje: `python3 tools/stranice.py` (treba Pillow za nove slike).
