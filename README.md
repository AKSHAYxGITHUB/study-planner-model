# AI-Based Personalised Student Study Plan & Progress Analyzer

A Streamlit application driven by the student's own numbers. You type your
subject marks, latest test scores and study habits; the app estimates how well
you know each of the 30 topics on the syllabus, predicts whether you are heading
for a shortfall, builds a dated revision schedule, and tracks what moves as you
log new results.

Everything runs locally with scikit-learn. There is no API key, no network call
and no external service — the whole project is reproducible from a fixed seed.

---

## Running it

```bash
pip install -r requirements.txt
python scripts/train.py          # generate the dataset and train the models
streamlit run app/Home.py
```

The app opens at <http://localhost:8501>. The training step is optional — the app
trains and caches the models on first run if the artifacts are missing — but
running it first makes the first page load instant.

Two checks are included:

```bash
python scripts/smoke_test.py     # compiles every chart spec
python scripts/app_test.py       # executes all five pages headlessly
```

---

## The pages

The app is a four-step flow.

| Step | Page | What it does |
|---|---|---|
| 1 | **Profile** | You enter five subject marks, five latest test scores, your study habits and your revision window |
| 2 | **Assessment** (same page) | Predicted risk, projected mark, topic-level mastery, and how you compare to the reference cohort |
| 3 | **Study Plan** | A dated schedule, adjustable live, with the reason behind every allocation |
| 4 | **Progress Analyzer** | Log new test scores and weekly hours; the models re-run and show what moved, plus a what-if sweep over study hours |
| — | **Model Report** | How the models were trained, what they score, and where they fall down |

Three sample profiles (struggling / average / high performer) are in the sidebar
of the Profile page if you want to see the whole flow without typing.

---

## The data

The starting point is `Student_Performance_Dataset_200.xlsx` — 200 real rows with
attendance and five subject marks per student. That records *outcomes* but not
*behaviour*, so `src/data_gen.py` builds three companion tables around each
student from one seeded RNG:

| Table | Rows | What it holds |
|---|---:|---|
| `students.csv` | 200 | the original records, plus a latent engagement score |
| `topics.csv` | 30 | six topics per subject, with difficulty, estimated hours and exam weight |
| `study_sessions.csv` | ~11,600 | twelve weeks of per-subject study time and self-reported focus |
| `quiz_attempts.csv` | ~9,800 | repeated topic quizzes scored 0–100 |

**These three tables are synthetic.** They are generated to be *consistent with*
each student's real marks, not measured from real students. Any claim the app
makes about the relationship between study habits and results is therefore a
claim about this generated data.

---

## How it works

### From typed marks to model inputs

The models were trained on sixteen engineered behaviour features, which no
student could reasonably type. `src/profile.py` derives them from the short
questionnaire instead, and every rule is listed in `FEATURE_NOTES` and shown in
the app under *How your answers became model inputs* — so the mapping is visible
rather than hidden.

### Topic mastery

For a typed-in profile, mastery per topic is anchored on a blend of the subject
mark and the latest test score (60/40 towards the test), adjusted for topic
difficulty. Within each subject the easier topics are assumed covered first,
based on the syllabus-coverage answer; topics not yet covered take an extra
penalty and are flagged as estimated everywhere they appear — the app never shows
an inference as though it were a measurement.

For the 200 training students, `src/mastery.py` instead uses a recency-weighted
average of their actual quiz attempts, with the weight halving every two attempts
going back.

### Study plan

Hours are allocated by a transparent priority score, not a black box:

```
priority = exam_weight × mastery_gap × difficulty_factor × subject_weight
```

Available time is divided in proportion to priority (capped so one topic cannot
take more than 22% of the plan), then laid out into 45–90 minute sessions on real
dates between today and the exam, respecting the student's chosen study days and
daily limit. Projected gain assumes diminishing returns: each focused hour closes
about 14% of the remaining gap to the target.

### Models

| Model | Algorithm | Result |
|---|---|---|
| Risk — behaviour only | Gradient boosting | CV accuracy **0.925**, recall **0.80**, ROC-AUC **0.912** |
| Risk — behaviour + attendance | Gradient boosting | CV accuracy **0.980**, recall **0.95**, ROC-AUC **0.981** |
| Projected mark | Gradient boosting regressor | R² **0.692**, MAE **6.88** marks |
| Learner personas | KMeans, k chosen by silhouette | k = **4**, silhouette **0.260** |

Five-fold stratified cross-validation for the classifier, plus a held-out 25%
split for the confusion matrix and permutation importance. Seed fixed at 42.

---

## Honest limitations

These are stated in the app as well, on the Model Report page.

1. **Attendance leaks the answer.** In the source file, attendance and final
   average mark correlate at **r = 0.995** — attendance alone almost perfectly
   determines the outcome. That is an artefact of how the source data was made.
   The app therefore runs on the **behaviour-only** model, and reports both so the
   difference is visible rather than hidden.
2. **The behaviour tables are synthetic**, so the models partly recover a
   relationship that was designed into the generator.
3. **200 students is a small sample.** The confusion matrix rests on a 50-student
   test split, where one student moves a cell by two percentage points.
4. **The projection is a band, not a number.** An MAE of roughly 7 marks is the
   real precision of the projected score.
5. **Mastery for topics you have not covered is inferred** from your subject
   mark, not measured, and is flagged as estimated wherever it appears.
6. **Your typed answers are mapped onto engineered features** by documented
   rules. The assessment is only as good as the honesty of the form.

---

## Layout

```
study-planner/
├── app/
│   ├── Home.py                     intake form and instant assessment
│   └── pages/                      study plan, progress analyzer, model report
├── src/
│   ├── config.py                   paths, constants, validated palette
│   ├── data_gen.py                 builds the extended dataset
│   ├── features.py                 16 behaviour features per student
│   ├── mastery.py                  recency-weighted topic mastery
│   ├── models.py                   training and evaluation
│   ├── planner.py                  priority scoring and scheduling
│   ├── viz.py                      shared Altair chart builders
│   ├── ui.py                       stylesheet and UI components
│   ├── profile.py                  typed marks -> mastery, features, predictions
│   └── app_state.py                cached accessors for the pages
├── scripts/
│   ├── train.py                    rebuild data and retrain
│   ├── smoke_test.py               compile every chart spec
│   └── app_test.py                 run all pages headlessly
├── data/raw/                       the original workbook
├── data/generated/                 the four generated CSVs
└── artifacts/                      models.joblib, metrics.json
```

## Chart design

All charts share one palette, assigned in a fixed order and checked for
colour-vision safety (worst adjacent pair ΔE 9.1 under protanopia, 19.6 under
normal vision, against the white app surface). Three of the five hues sit below
3:1 contrast on white, so every chart that uses them carries direct value labels
— the number is never only readable from the colour. Status colours (good /
warning / critical) are reserved for risk bands and always ship with an icon and
a text label beside them.
