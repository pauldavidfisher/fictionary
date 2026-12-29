# Word Bridge data

`words.npz` holds about 30,000 everyday English words and their meaning vectors, taken from
**ConceptNet Numberbatch 17.06** (https://github.com/commonsense/conceptnet-numberbatch) by Luminoso
Technologies / the ConceptNet project, licensed **CC BY-SA 4.0**. This subset (English words filtered by
frequency and WordNet, vectors stored as 16-bit floats) is shared under the same licence.

Word list filtering used **WordNet 3.0** (Princeton University, WordNet licence) and **GloVe**
(Stanford NLP, Public Domain Dedication and License) for word frequency order.

`puzzles.json` (the daily puzzles) and `forms.json` (word forms) were generated from the above with
the scripts in `tools/bridge/`.
