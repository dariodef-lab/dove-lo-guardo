# Dove lo guardo

La watchlist di [dariodef su Letterboxd](https://letterboxd.com/dariodef/watchlist/), con sotto ogni film dove si può vedere in Italia: abbonamento, gratis, noleggio, acquisto o cinema. I dati arrivano da JustWatch.

**Pagina:** https://dariodef-lab.github.io/dove-lo-guardo/

## Come funziona
- `scripts/update.py` legge la watchlist pubblica di Letterboxd e chiede a JustWatch le offerte per ogni film. Scrive `docs/data.json`.
- `.github/workflows/aggiorna.yml` lo fa girare da solo ogni 3 ore e pubblica la cartella `docs/` su GitHub Pages.
- `docs/index.html` è la pagina: legge `data.json` e mostra i film con i filtri.

Per aggiornare subito: tab **Actions** → *Aggiorna watchlist* → **Run workflow**.
