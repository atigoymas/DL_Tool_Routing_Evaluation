# Banking77 test split

`banking77_test.json` is the test split of **Banking77**: 3,080 customer messages, 40 for each of the 77 intents. Each row has:

- `text`: the customer message
- `label`: intent number (0–76), matching `data/tools.json`
- `intent`: intent name

`prepare_dataset.py` samples messages from this file to build `data/test_cases.json`.

**Source:** Hugging Face `legacy-datasets/banking77`, downloaded 2026-11-24.

**Citation:** I. Casanueva, T. Temčinas, D. Gerz, M. Henderson and I. Vulić. *Efficient Intent Detection with Dual Sentence Encoders.* Proceedings of the 2nd Workshop on NLP for Conversational AI, 2020.

**License:** CC BY 4.0.
