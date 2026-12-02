# fin-research-agent

Agent de recherche financière qui tourne en local, construit avec [Strands Agents](https://strandsagents.com) et un modèle [Ollama](https://ollama.com).
L'agent répond aux questions financières en appelant des outils Python qui lisent des prix historiques (CSV). Il n'invente pas les chiffres.

## Prérequis

- Python 3.11+
- Ollama installé et lancé

## Installation

```bash
ollama pull qwen3:8b
pip install -r requirements.txt
```

Vérifier que le serveur Ollama répond :

```bash
curl http://localhost:11434/api/tags
```

## Lancement

Depuis le dossier `fin-research-agent/` :

```bash
python main.py
```

L'agent reçoit la question « Calculate the total return of BTC », appelle l'outil `get_returns("BTC")`, puis affiche sa réponse, les messages échangés et les métriques.

## Structure

```
fin-research-agent/
├── main.py                  # point d'entrée : envoie une question à l'agent
├── data/
│   └── BTC.csv              # prix journaliers BTC/USDT
├── src/
│   ├── agent.py             # modèle Ollama + agent Strands
│   └── tools/
│       └── financial.py     # outils financiers (get_returns)
└── tests/
    └── test_financial.py
```

## Outils

| Outil                 | Rôle                                                          |
|-----------------------|---------------------------------------------------------------|
| `get_returns(ticker)` | Rendement total en %, de la première à la dernière clôture du CSV |

## Données

Chaque actif est un fichier `data/<TICKER>.csv`, avec ces colonnes :

```
date,open,high,low,close,volume
2026-11-03,76816.01,78063.30,76388.88,77453.86,12560.18
```

`BTC.csv` contient 29 jours de prix réels de la paire BTC/USDT, du 3 novembre au 1er décembre 2026 (source : API publique Binance, volume en BTC). Sur cette période, `get_returns("BTC")` renvoie **-22,93 %**.

Pour ajouter un actif, déposer un fichier au même format, par exemple `data/ETH.csv`.

