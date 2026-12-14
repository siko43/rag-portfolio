# PLAN – Projekt 01: Document Q&A with Citations

Status: **byggd** (2026-12-14). Avvikelser från planen:
- `index.py` och `retrieve.py` slogs ihop till `index.py`. Lagt till: `corpus.py` (cachat index),
  `evaluate.py`, `service.py` och `scripts/update_readme.py`.
- Utöver golden set finns ett dev-set med 8 frågor (`data/eval/dev.jsonl`), som bara används för att välja tröskeln.
- Resultat och slutsatser finns i README.md, intervjuunderlag i INTERVIEW.md.

## Mål

Användaren laddar upp PDF:er och ställer frågor på svenska eller engelska. Svaret:
- bygger bara på de uppladdade dokumenten,
- visar alltid källfil och sida för varje påstående,
- blir "Jag vet inte" (svensk fråga) eller "I don't know" (engelsk fråga) när evidensen är svag.

Mätning: golden set med 20 frågor, 3 chunkstorlekar jämförs, hit rate@k och latens per fråga.

## Data

- **Källa:** 2–3 SOU-betänkanden som PDF, hämtade via Riksdagens öppna data
  (data.riksdagen.se, dokumenttyp `sou`). Riksdagen anger att datan får användas fritt.
  SOU-texter är dessutom allmänna handlingar som enligt 9 § upphovsrättslagen saknar upphovsrätt.
  Källa, länk och licens skrivs in i README för varje fil.
- Jag väljer betänkanden med tydlig textstruktur (inte skannade) och kontrollerar licensen
  innan jag laddar ner. PDF:erna committas inte. Ett skript laddar ner dem med kontrollsumma.
- Dokumenten är på svenska. De engelska frågorna testar alltså också svensk-engelsk
  sökning, vilket är skälet till att vi använder multilingual-e5.

## Golden set (`data/eval/golden.jsonl`)

20 frågor, en rad var:
`{"id", "lang": "sv"|"en", "question", "answerable": bool, "relevant": [{"file", "page"}], "key_facts": [...]}`

- 10 på svenska, 10 på engelska.
- 16 som går att besvara: rätt fil och sida(or) är märkta för hand, plus 1–3 nyckelfakta
  som ett korrekt svar måste innehålla.
- 4 som inte går att besvara (rimligt ämne, men svaret finns inte i dokumenten). De testar
  "Jag vet inte".
- Jag skriver frågorna utifrån de faktiska sidorna. **Du bör granska dem.** De är grunden
  för alla siffror.

## Arkitektur

```
PDF ─▶ pypdf (text per sida) ─▶ core.chunking (per sida, ord-fönster med överlapp)
    ─▶ core.embeddings (E5, "passage: ") ─▶ Chroma (cosinus, en samling per chunkstorlek)

Fråga ─▶ E5 ("query: ") ─▶ Chroma top-k ─▶ evidens-spärr ─▶ prompt med numrerade utdrag
     ─▶ core.llm (qwen2.5:7b) ─▶ citatkontroll ─▶ svar + [fil, sida]
```

Filer i `projects/01-document-qa/`:

| Fil | Gör |
|---|---|
| `doc_qa/pdf.py` | PDF → `[(sida, text)]`, rensar tomma sidor |
| `doc_qa/index.py` | Chunkar, bäddar in och lagrar i Chroma |
| `doc_qa/retrieve.py` | Vektorsökning, returnerar chunk + poäng |
| `doc_qa/bm25.py` | BM25 i ren Python (baseline) |
| `doc_qa/answer.py` | Evidens-spärr, prompt, citatkontroll, "Jag vet inte" |
| `doc_qa/api.py` | FastAPI: `POST /documents` (uppladdning), `POST /ask` |
| `app.py` | Streamlit: ladda upp, fråga, visa svar med klickbara källor |
| `scripts/download_data.py` | Hämtar PDF:erna |
| `scripts/run_eval.py` | Kör hela evalen och sparar `results/<datum>.json` |
| `tests/` | Enhetstester (falsk embedder och falsk LLM, inget nätverk) |

## Hur "Jag vet inte" och citat garanteras

Tre spärrar, i ordning:
1. **Poängspärr:** om bästa chunkens cosinuslikhet är under ett tröskelvärde svarar vi
   "Jag vet inte" utan att anropa LLM:en. Det är billigt och deterministiskt.
2. **Prompt:** modellen får numrerade utdrag [1]..[k] och instruktionen att bara använda dem,
   citera med [n] och svara exakt "Jag vet inte" annars.
3. **Citatkontroll i kod:** varje [n] i svaret måste peka på ett utdrag som faktiskt skickades.
   Ogiltiga citat tas bort. Har svaret inget giltigt citat ersätts det med "Jag vet inte".
   Källfil och sida hämtas från utdragets metadata, aldrig från modellens text.

Tröskeln väljs på golden set och rapporteras öppet. Med bara 20 frågor finns risk för
överanpassning, och det skrivs in under begränsningar.

## Eval (`uv run python projects/01-document-qa/scripts/run_eval.py`)

För varje chunkstorlek **100 / 250 / 500 ord** (överlapp 20 %) och varje fråga:

| Mått | Definition |
|---|---|
| hit rate@1, @3, @5 | andel besvarbara frågor där minst en rätt (fil, sida) finns bland topp-k |
| MRR | medel av 1/rang för första rätta träffen |
| sökningslatens | p50 / p95 / max, sekunder per fråga |
| total latens | sökning + LLM, p50 / p95 / max |
| citatträff | andel svar där minst ett citat pekar på rätt (fil, sida) |
| nyckelfakta | andel besvarbara frågor där svaret innehåller nyckelfakta (enkel strängmatchning) |
| korrekt "Jag vet inte" | andel obesvarbara frågor som får "Jag vet inte" |
| felaktigt "Jag vet inte" | andel besvarbara frågor som får "Jag vet inte" |
| tokens och kostnad | summerat från LLM-loggen |

**Baseline:** BM25 (nyckelordssökning, ren Python) med samma chunkar, jämförd på hit rate@k
och MRR. Då syns vad embeddings faktiskt tillför, särskilt på de engelska frågorna mot svensk text.

Resultatet sparas som `results/<YYYY-MM-DD>.json`. Finns filen redan samma dag får den suffix
(`_2`) i stället för att skrivas över. Filen innehåller git-commit, modell, inställningar,
svar per fråga och sammanställning. README-tabellen genereras från filen.

## Byggordning (små commits)

1. Beroenden: `pypdf`, `chromadb`, `fastapi`, `uvicorn`, `python-multipart`, `streamlit` (alla gratis)
2. `download_data.py` + val av SOU, licens dokumenterad
3. `pdf.py` + tester
4. `index.py` + `retrieve.py` + tester
5. `bm25.py` + tester
6. `answer.py` (spärrar, prompt, citatkontroll) + tester med falsk LLM
7. Golden set, 20 frågor
8. `run_eval.py` → första riktiga körningen → `results/`
9. `api.py` + tester (FastAPI TestClient)
10. `app.py` (Streamlit)
11. README (Mermaid, ≤ 5 kommandon, resultattabell, baseline, begränsningar, What I'd do next)
12. INTERVIEW.md utifrån de riktiga siffrorna
13. ROADMAP: 01 → done

## Definition av klart

- [ ] README enligt mallen, siffror bara från `results/`
- [ ] Golden set, 20 frågor, sv + en
- [ ] Ett kommando kör evalen och sparar `results/<datum>.json`
- [ ] Enhetstester, grön CI (lokalt: ruff + pytest; push görs först efter ditt ok)
- [ ] INTERVIEW.md: 5 frågor med svar, 3 designbeslut, vad som gick fel och hur det löstes

## Beslut jag tagit (säg till om du vill ändra)

- Avböjandet följer frågans språk: "Jag vet inte" / "I don't know".
- Chunkstorlek räknas i ord, inte i tokens, så att ingen tokenizer behövs.
- Streamlit anropar pipelinen direkt och FastAPI är ett separat gränssnitt. Då räcker en process för UI:t.
- Svarets korrekthet mäts med nyckelfakta och inte med LLM-som-domare. Det är enkelt och
  reproducerbart, men grovt. LLM-domare hör hemma i projekt 06.
