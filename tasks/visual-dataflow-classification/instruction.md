# Investigate the Glass dataset in Orange

You are given `/workspace/glass.tab`, the UCI Glass Identification dataset in
Orange's native tab format. It has nine continuous chemical/optical measurements
(`RI`, `Na`, `Mg`, `Al`, `Si`, `K`, `Ca`, `Ba`, `Fe`) and a `Type` column that is
**already marked as the target/class** (glass types `glass_1`, `glass_2`,
`glass_3`, `glass_5`, `glass_6`, `glass_7`). Because `Type` is already the target,
the File widget loads it with the right roles automatically — you do NOT need to
edit any column roles.

Use the `computer` MCP tools and the on-screen Orange (Orange Data Mining) canvas
only. Build the data-flow by placing widgets on the canvas and wiring them
together. Read the canvas state by taking screenshots.

Do not use a terminal. Do not use shell commands, direct filesystem inspection,
code, scripts, command-line data tools, or any non-Orange data-processing
workflow. Do not browse the web, search the internet, query external sources,
look up the dataset, use online resources, or use any internet/external-source
lookup. All work must be done inside the visible Orange canvas using the
`computer` tools.

This is a DATA INVESTIGATION, not just "build a pipeline". Using ONLY the Orange
canvas, investigate `glass.tab` and produce:

1. **A classification workflow** that loads `glass.tab` with a **File** widget and
   **compares at least two different classifier models** (for example Random
   Forest vs Tree, or kNN vs Logistic Regression) using a **Test & Score** widget
   with cross-validation. Wire both learners into the same Test & Score so their
   cross-validated scores are compared side by side.
2. **A feature ranking.** Add a **Rank** widget (fed from the File data) and
   **Save its output** to `/workspace/ranked.csv` via a Save Data widget. This
   tells you which measurements best predict the glass type.
3. **Predictions** for the data, saved to `/workspace/predictions.csv` (wire a
   Predictions widget — or Test & Score's predictions — into a Save Data widget).
   Use a model good enough to predict the **minority glass types**, not just the
   common ones; a weak model collapses onto the majority classes.
4. **A Scatter Plot of the two most informative features** (per your ranking from
   step 2), saved to `/workspace/scatter.png` using the Scatter Plot widget's
   save/export image action.

Save `/workspace/workflow.ows` and re-save as you go.

PRIORITY (do these first, in order): (1) File widget loading `glass.tab`, (2) a
classification learner wired to a Test & Score, (3) a **second** learner wired
into the same Test & Score (model comparison), (4) save `/workspace/workflow.ows`,
(5) Rank -> Save Data exporting `/workspace/ranked.csv`, (6) Predictions -> Save
Data exporting `/workspace/predictions.csv`. The Scatter Plot + `scatter.png` is
the LAST step — only do it after the above are saved.

IMPORTANT — save early and often: each part is scored independently, so save
`/workspace/workflow.ows` as soon as you have the File widget placed, and re-save
after every widget you add or wire. Export the CSVs as soon as the producing
widget has data. The grader only ever sees the saved files, so partial-but-saved
work scores partial credit while unsaved work scores zero. Do not wait until the
end to save.

You can call the `time_remaining` tool at any point to see how much of your time
budget is left; spend it on saving the highest-value deliverables first.

Your final deliverables are:

- `/workspace/workflow.ows` - the saved Orange workflow scheme
- `/workspace/ranked.csv` - the Rank widget output (feature names + scores)
- `/workspace/predictions.csv` - predicted glass types for the dataset rows
- `/workspace/scatter.png` - the saved scatter plot of the two most informative
  features

Grading is deterministic. It parses the saved `workflow.ows` to confirm the
widgets are present and wired (File, two distinct learners, Test & Score, Rank,
Predictions/Save Data, Scatter Plot), checks `ranked.csv` puts the truly
informative measurements on top, checks `predictions.csv` covers the minority
glass types, and checks `scatter.png` is a valid non-blank image. Wire the
widgets together so data actually flows through the workflow; widgets merely
dropped on the canvas without connections will not score.
