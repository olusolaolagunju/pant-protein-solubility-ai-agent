# How soluble is this plant protein?

Solubility decides whether a plant protein works in a drink, a sauce or a meat alternative, and it changes with the protein, the pH and the processing. The measurements exist, but they are scattered across thousands of papers.

This project uses 1,443 of those papers to build and test a model that predicts solubility, and lets an AI agent explain each prediction with its evidence.

### [Try the live demo](https://plantprotein-solubility-ai-agent-web.vercel.app/)

![The predictor: solubility of pea protein isolate across pH, with published measurements](images/predictor.png)

## What you can do

- **Predict:** choose a protein, its form, the pH and any treatment. You get a predicted solubility, a likely range and the closest published samples.
- **Ask the agent:** type a question in plain English. A language model (Google Gemini) calls the prediction model and explains the result. Every call it makes is listed, so you can check its numbers.
- **Check it yourself:** compare predictions with measurements from 289 papers the model never saw, then open the original paper.

![The agent compares pea and soybean isolate and lists the tool calls it made](images/agent.png)

## How well does it work?

Tested on 4,896 measurements from 289 papers that were kept out of training:

| Method | Variation explained (R²) | Average error (percentage points) |
|---|---|---|
| Average for that protein and pH | 0.23 | 22.0 |
| Random Forest | 0.35 | 20.0 |
| **XGBoost (used in the demo)** | **0.35** | **20.1** |

The model beats a simple average, but its accuracy is modest. It is useful for screening ideas, not for replacing a lab test. That is why each prediction comes with a range, which held the measured value 82% of the time.

**Why it is hard:** labs measure solubility in different ways, and papers often leave out details such as centrifuge speed and buffer. About 83% of the values were also read from figures, so they are estimates.

## How it works

1. **Clean the data.** 114,646 published values were filtered to 23,778 comparable measurements. Mislabelled proteins were corrected; for example, buckwheat had been filed under wheat.
2. **Train and compare two models.** Random Forest and XGBoost predict solubility from five inputs: pH, protein source, protein form, treatment and heating temperature.
3. **Test on unseen papers.** Whole papers were held out, so the model is never tested on a paper it learned from.
4. **Give the model to an agent.** The agent must get every predicted number from the model. It reports the range and says when two samples cannot be told apart.

**Built with:** Python, scikit-learn, XGBoost, JavaScript, Google Gemini, Model Context Protocol (MCP), Vercel.

## Data and credit

The measurements come from the [Protein Database of Functionality](https://dzjxzyd.github.io/Protein-Database_Functionality/) by Xu, Xue and Du (2026), [doi:10.26434/chemrxiv.15014197/v2](https://chemrxiv.org/doi/full/10.26434/chemrxiv.15014197/v2). They are licensed [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) for non-commercial use with credit, and were filtered, corrected and summarised here.

Created by [Olusola Olagunju](https://github.com/olusolaolagunju), Ph.D. candidate, Kansas State University, with the help of an AI coding assistant.

<details>
<summary><b>For developers: files and how to run it</b></summary>

| Path | Contents |
|---|---|
| `1_clean.py`, `2_train.py`, `3_export.py` | Clean the data, train the models, export them for the website |
| `features.py` | The five inputs and the treatment groups |
| `web/` | The website, the prediction API and the agent (`web/api/agent.js`) |
| `solubility_server.py` | The same model as an MCP server, for agents on your computer |
| `tests/` | Checks that the Python, website, API and MCP versions agree |

- **Website:** `node dev_server.js`, then open http://127.0.0.1:8090. The agent also needs a `GEMINI_API_KEY` environment variable.
- **MCP server:** `uv run solubility_server.py`
- **Retrain:** download `flat_solubility.csv.zip` from the database into a folder named `raw/`, run `pip install -r requirements.txt`, then run the three numbered scripts in order.
- **API example:** [`/api/predict?source=Pea&form=Isolate&ph=7`](https://plantprotein-solubility-ai-agent-web.vercel.app/api/predict?source=Pea&form=Isolate&ph=7)

</details>
