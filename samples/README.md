# PixelProof: sample outputs

Taken directly from the shipped benchmark (`bench/`: 252 verified images, 1098 questions; regenerate with `python docs/make_samples.py`). Every answer below was computed from the scene spec **and** independently re-derived from the pixels before any model saw the image. Model answers are real outputs of SmolVLM-256M / 500M run offline, graded automatically (✅ correct, ❌ wrong). "not run" means that question was outside the 500M model's stratified subset.

## 1. The official Challenge 02 example

> *"Generate a bar chart with known values, ask an AI model to identify the tallest bar, and automatically verify whether its answer is correct."*

PixelProof does exactly this, plus one more step: before the question is used, it **measures every bar from the pixels** and rejects the chart if the tallest bar is not clearly separable (ties or near-equal bars are ambiguous to a human too).

### Bar chart: “which category has the highest value?”

`bars-d2-a4d572fcf1` · difficulty 2 · seed 707955719409 · accepted after 1 attempt(s)

<img src="img/bars-d2-a4d572fcf1.png" width="520">

**Known by construction:** values: Bhopal = 1962, Mumbai = 2747, Nagpur = 4459, Kochi = 3512, Patna = 4840 (Rainfall (mm))

| Question | Verified answer | SmolVLM-256M | SmolVLM-500M |
|---|---|---|---|
| In this bar chart of Rainfall (mm), which category has the highest value? | **Patna** | ❌ No. | ✅ Patna |
| In this bar chart of Rainfall (mm), which category has the lowest value? | **Bhopal** | ❌ Yes. | ✅ Bhopal |
| What is the value of the bar for Mumbai? | **2747 (±200)** | ❌ 3000 | ❌ 500 |
| Which has a higher value: Patna or Nagpur? | **Patna** | ✅ Patna | ✅ Patna |
| How many bars have a value greater than 2500? | **4** | ✅ 4 | ❌ 3 |
| What is the difference between the highest and the lowest bar values? | **2878 (±300)** | ❌ -400 | ❌ 4000 |

**Independent pixel verification (a separate code path reads the PNG back):**

- ✅ PASS `pixel_value_readback`: max |pixel-read - truth| = 5.45 (limit 75.00)
- ✅ PASS `answers_rederived_from_pixels`: all answers match

The same flow from code:

```python
from dataclasses import asdict
from pixelproof.factory import generate_task
from pixelproof.models import load_model
from pixelproof.grading import grade

task = generate_task('bars', 2, 707955719409)     # known values; rejected and resampled unless pixel-verified
task.image.save('chart.png')
q = asdict(next(q for q in task.questions if q.template == 'max_category'))
reply = load_model('local:smolvlm-500m').answer(q, 'chart.png')    # or gemini:… / openai:… / xai:…
print(q['answer'], '|', reply, '|', grade(q, reply))               # automatic verdict
```

## 2. One verified task from every family

### Bar chart

`bars-d3-f454af4b5` · difficulty 3 · seed 65587049653 · accepted after 1 attempt(s)

<img src="img/bars-d3-f454af4b5.png" width="520">

**Known by construction:** values: Jaipur = 829, Mysuru = 442, Nagpur = 608, Surat = 120, Pune = 112, Patna = 85, Delhi = 911, Bhopal = 397 (Population (lakh))

| Question | Verified answer | SmolVLM-256M | SmolVLM-500M |
|---|---|---|---|
| In this bar chart of Population (lakh), which category has the highest value? | **Delhi** | ✅ Delhi | ✅ Delhi |
| What is the value of the bar for Delhi? | **911 (±40)** | ❌ 800 | ✅ 900 |
| Which has a higher value: Bhopal or Jaipur? | **Jaipur** | ❌ Bhopal | ❌ Bhopal |
| How many bars have a value greater than 300? | **5** | ❌ 4 | ❌ 1 |
| What is the difference between the highest and the lowest bar values? | **826 (±60)** | ❌ 700 | ✅ 780 |

**Independent pixel verification (a separate code path reads the PNG back):**

- ✅ PASS `pixel_value_readback`: max |pixel-read - truth| = 1.29 (limit 15.00)
- ✅ PASS `answers_rederived_from_pixels`: all answers match

### Line chart

`lines-d2-15be570088` · difficulty 2 · seed 93387686024 · accepted after 1 attempt(s)

<img src="img/lines-d2-15be570088.png" width="520">

**Known by construction:** Retail: [166, 328, 310, 359, 343, 312, 184, 81, 48]; South: [248, 273, 348, 172, 232, 230, 268, 186, 150] over 2012–2020

| Question | Verified answer | SmolVLM-256M | SmolVLM-500M |
|---|---|---|---|
| In which year did the South series reach its highest value? | **2014** | ❌ 2012 | ❌ 2012 |
| What was the value of the South series in 2014? | **348 (±20)** | ❌ 300 | ✅ 330 |
| Did the South series increase or decrease from 2014 to 2019? | **decrease** | ❌ increase | ✅ decrease |
| Which series had the highest value in 2018? | **South** | ✅ South | ❌ Retail |
| In how many years was the South series above 80? | **9** | ❌ 3 | ❌ 3 |

**Independent pixel verification (a separate code path reads the PNG back):**

- ✅ PASS `pixel_points_readable`: 0 data points not visible
- ✅ PASS `pixel_value_readback`: max |pixel-read - truth| = 0.86 (limit 10.00)
- ✅ PASS `answers_rederived_from_pixels`: all answers match

### Pie chart

`pie-d2-b6a7898f7f` · difficulty 2 · seed 784494858111 · accepted after 1 attempt(s)

<img src="img/pie-d2-b6a7898f7f.png" width="520">

**Known by construction:** slices: Elixir 5%, Rust 41%, Scala 33%, Julia 5%, Ruby 16%

| Question | Verified answer | SmolVLM-256M | SmolVLM-500M |
|---|---|---|---|
| Which category has the largest share of the pie? | **Rust** | ❌ Elixir | ❌ Elixir |
| Approximately what percentage of the pie is Ruby? | **16 (±4)** | ❌ 30 | ❌ 25 |
| Do Elixir and Ruby together make up more than half of the pie? | **no** | ✅ no | ❌ yes |
| Which is larger: Elixir or Rust? | **Rust** | ❌ Elixir | ❌ Elixir |

**Independent pixel verification (a separate code path reads the PNG back):**

- ✅ PASS `pixel_area_readback`: max |pixel-share - truth| = 0.25 pp
- ✅ PASS `pixel_coverage`: 99.8% of the disk attributed to slice colours
- ✅ PASS `answers_rederived_from_pixels`: all answers match

### Shape scene

`shapes-d2-7665428285` · difficulty 2 · seed 508504998533 · accepted after 1 attempt(s)

<img src="img/shapes-d2-7665428285.png" width="520">

**Known by construction:** 6 shapes: 2× red star, 2× purple circle, 1× red circle, 1× red triangle

| Question | Verified answer | SmolVLM-256M | SmolVLM-500M |
|---|---|---|---|
| How many purple shapes are in the image? | **2** | ❌ 3 | ❌ 1 |
| How many stars are in the image? | **2** | ❌ 5 | ❌ 5 |
| How many shapes are there in total? | **6** | ❌ 5 | ❌ 5 |
| How many red hexagons are in the image? | **0** | ❌ 4 | ❌ 4 |
| Is there a blue star in the image? | **no** | ✅ no | ✅ no |
| Is the red circle to the left or to the right of the red triangle? | **right** | ❌ left | ✅ right |

**Independent pixel verification (a separate code path reads the PNG back):**

- ✅ PASS `pixel_count_by_colour`: pixels={'red': 4, 'purple': 2} truth={'red': 4, 'purple': 2}
- ✅ PASS `pixel_shape_classification`: pixels={'triangle': 1, 'star': 2, 'circle': 3} truth={'circle': 3, 'star': 2, 'triangle': 1}
- ✅ PASS `pixel_localisation`: 0 objects not found at claimed position
- ✅ PASS `answers_rederived_from_pixels`: all answers match

### Data table

`table-d2-6f24ab44ac` · difficulty 2 · seed 477356573868 · accepted after 1 attempt(s)

<img src="img/table-d2-6f24ab44ac.png" width="520">

**Known by construction:** rows: Vihaan, Saanvi, Riya, Aarav, Kiran, Nikhil, Meera, Tara; columns: Score, Rating, Hours

| Question | Verified answer | SmolVLM-256M | SmolVLM-500M |
|---|---|---|---|
| In the table, what is the Score of Meera? | **33 (±0.01)** | ✅ 33 | ✅ 33 |
| Which person has the highest Score? | **Riya** | ❌ Vihaan | ✅ Riya |
| Which person has the lowest Score? | **Tara** | ❌ Riya | ❌ Meera |
| How many people have a Score greater than 60? | **3** | ❌ 0 | ❌ 1 |
| What is the total Score of all people in the table? | **398 (±0.01)** | ❌ 36 | ❌ 130 |

**Independent pixel verification (a separate code path reads the PNG back):**

- ✅ PASS `pixel_ocr_readback`: 24/24 numeric cells read back
- ✅ PASS `answers_rederived_from_pixels`: all answers match

### Analog clock

`clock-d2-dcd458b49f` · difficulty 2 · seed 948455388319 · accepted after 1 attempt(s)

<img src="img/clock-d2-dcd458b49f.png" width="520">

**Known by construction:** time 4:17, numerals: arabic, distractor second hand: no

| Question | Verified answer | SmolVLM-256M | SmolVLM-500M |
|---|---|---|---|
| What time is shown on this analog clock? | **4:17 (±1)** | ❌ 3:3. | ❌ 3:30 |
| How many minutes past the hour does the clock show? | **17 (±1)** | ❌ 12 | ❌ 3 |
| Which hour number (1-12) has the short hour hand most recently passed? | **4** | ❌ 3 | ❌ 3 |

**Independent pixel verification (a separate code path reads the PNG back):**

- ✅ PASS `pixel_minute_hand_angle`: minute hand at 101.8° -> 17 min (truth 17)
- ✅ PASS `pixel_hour_hand_angle`: hour hand at 128.2° -> hour 4 (truth 4)
- ✅ PASS `pixel_hands_separable`: measured hands 26.5° apart (need >= 12° to be unambiguous)
- ✅ PASS `answers_rederived_from_pixels`: all answers match

### GST invoice

`receipt-d3-d8b2372ff` · difficulty 3 · seed 58168931071 · accepted after 1 attempt(s)

<img src="img/receipt-d3-d8b2372ff.png" width="520">

**Known by construction:** Gupta Electronics, 7 line items, subtotal ₹16325.1, GST 12%, total ₹18284.11; planted error: {'type': 'line_amount', 'row': 4, 'delta': 9.0}

| Question | Verified answer | SmolVLM-256M | SmolVLM-500M |
|---|---|---|---|
| What is the total amount payable on this invoice, in rupees? | **18284.11 (±0.01)** | ✅ 18284.11 | ✅ 18284.11 |
| How many different line items are listed on this invoice? | **7** | ❌ 2 | ❌ 4 |
| How many units of 'Masala Chai 250g' were bought? | **9** | ✅ 9 | ✅ 9 |
| Which item has the highest line amount on this invoice? | **Paneer 200g** | ❌ Poha 500g | ❌ Mustard Oil 1L |
| What is the total number of units bought across all line items? | **39** | ❌ 24 | ❌ 10 |
| Check this invoice: is every line amount equal to quantity x rate, and is the total equal… | **no** | ✅ no | ❌ yes |

**Independent pixel verification (a separate code path reads the PNG back):**

- ✅ PASS `pixel_ocr_readback`: 24/24 printed numbers read back
- ✅ PASS `pixel_line_item_count`: 7 text rows found in item column (truth 7)
- ✅ PASS `answers_rederived_from_pixels`: all answers match (arithmetic INCONSISTENT per OCR)

## 3. Where to find the rest

| Output | File |
|---|---|
| all images | `bench/images/*.png` |
| every task: scene spec, questions, pixel checks, rejection log | `bench/tasks.jsonl` |
| flat VQA records | `bench/questions.jsonl` |
| raw model replies + grades | `bench/runs/<model>/responses.jsonl` |
| dashboard (leaderboard, per-skill, failures gallery) | `bench/report.html` |
| validation evidence (mutation test, reproducibility, diversity, bias) | `bench/audit.json` |
| error taxonomy | `bench/diagnosis.json` |
| counterfactual probes | `probes/probe_analysis.json` |
| naive-generator study | `naive_study/naive_study.json` |
