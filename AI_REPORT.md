# AI Report

## Pouzite AI nastroje

- Codex / ChatGPT pro navrh API a implementaci FastAPI sluzby

## Priklady promptu

- "Navrhni jednoduche REST API pro object storage sluzbu ve FastAPI."
- "Implementuj upload souboru pomoci multipart/form-data, ulozeni na disk a metadata do JSON souboru."
- "Dopln kontrolu pristupu k souborum podle user_id z HTTP hlavicky."

## Co AI vygenerovala spravne

- zakladni strukturu REST API
- praci s `UploadFile` ve FastAPI
- generovani unikatniho ID souboru
- oddeleni souboru podle `user_id`

## Co bylo nutne opravit

- doplnit konzistentni format metadat
- osetrit chyby pri pristupu k souborum
- upravit odpovedi endpointu podle zadani

## Jake chyby AI udelala

- puvodni navrh neobsahoval seznam souboru `GET /files`
- bylo potreba doplnit kontrolu opravnani pri stazeni a mazani
- bylo nutne upresnit strukturu ulozeni na disku a metadata souboru
