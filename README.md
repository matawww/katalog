# MTHtech katalog – lasersko graviranje

Web katalog: https://matawww.github.io/katalog/

- `index.html`, `app.css`, `app.js` – web stranica (kategorije, pretraga, odabir proizvoda, upit za cijenu)
- `data.js` – podaci o proizvodima (368 proizvoda, 9 kategorija)
- `ds/` – MTHtech design system (fontovi i tokeni)

Upit: kupac klikom označi proizvode, odabir se pamti u pregledniku. U panelu „Upit” upiše podatke
i pošalje e-mailom (otvara mail aplikaciju, adresa info@mthtech.hr) ili kopira tekst upita i pošalje porukom.

Objava: Settings → Pages → Deploy from a branch → `main` / `(root)`.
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
