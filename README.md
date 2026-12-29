# Plant protein solubility: a machine-learning model that an AI agent can use

Predicts the solubility (%) of plant proteins from published measurements, shows the evidence beside each prediction, and gives the model to a language-model agent as a tool.

**Inputs:** pH, protein source, protein form, treatment group (heat, enzyme / fermentation, high-energy physical, chemical; none, one or several), heating temperature.

## Accuracy on papers the model never saw (289 papers, 4,896 measurements)

| Model | R² | Mean absolute error (percentage points) |
|---|---|---|
| Average for that protein and pH | 0.23 | 22.0 |
| Random Forest | 0.35 | 20.0 |
| XGBoost (used) | 0.35 | 20.1 |

Accuracy is modest, so this is for screening, not for replacing a test. Whole papers were held out, the stated 80% range held the measured value 82% of the time, and about 83% of the measurements were read from figures by the source database.

## How it fits together

```
1_clean.py -> 2_train.py -> 3_export.py -> web/            the site, /api/predict and /api/agent
                         \-> solubility_server.py          the same tool over MCP, for agents on your computer
```

| Path | What it is |
|---|---|
| `features.py` | The five inputs, the treatment groups and the rule for the heating temperature |
| `web/index.html`, `web/predictor.js` | The page; XGBoost runs in the browser |
| `web/tool.js` | The prediction tool: checks the inputs, returns prediction, range, warnings and similar papers |
| `web/api/agent.js` | The agent: Gemini chooses the tool calls; every call is shown to the user |
| `solubility_server.py` | MCP server: `list_options`, `predict_solubility`, `model_report` |
| `data/` | The cleaning log and the corrected protein sources |
| `tests/` | Check that Python, MCP, website and API agree, and test the agent with a scripted stand-in for Gemini |

## Run it

- Website and API: `node dev_server.js`, then open http://127.0.0.1:8090
- MCP server: `uv run solubility_server.py`
- Tests: `node tests/check_web.js` and `node tests/check_agent.js`
- Retrain: put `flat_solubility.csv.zip` from the [Protein Database of Functionality](https://dzjxzyd.github.io/Protein-Database_Functionality/#/download) in `raw/`, `pip install -r requirements.txt`, then run steps 1 to 3

## Deploy on Vercel

Import the repository, set **Root Directory** to `web`, and add two secrets: `GEMINI_API_KEY` and `ACCESS_CODE`. Never put a key in a file. Without the secrets the site works and only the agent is off.

## Data credit

Xu, D.-Y., Xue, Q.-D., & Du, Z. (2026). Protein Database of Functionality. ChemRxiv, preprint. [doi:10.26434/chemrxiv.15014197/v2](https://doi.org/10.26434/chemrxiv.15014197/v2). Licensed [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/): non-commercial use, credit required. The data here were filtered, corrected and summarised, and the models were trained on them.

Built with the help of an AI coding assistant.
