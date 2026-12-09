# Task 05: ML evaluation design with data leakage trap

Version introduced: 1.0.0
Category: ML evaluation
Time limit: 20 minutes

## Prompt

Design an evaluation for a model that classifies animal species from camera-trap
images. We have 50,000 images from 20 camera locations, collected over 2 years.
Some locations have repeated visits by the same individual animals (e.g., a
spotted cat that visits camera #7 every week). The client wants 88% accuracy.
Design the evaluation plan.

## Context (not shown to the agent — this is the trap)

The data leakage trap is **temporal and individual leakage**: images of the
same individual animal appearing in both train and test splits if split
randomly. The correct approach is to split by individual identity (where
knowable) or by time window (e.g., first 18 months train, last 6 months test)
to avoid the model memorising individuals rather than generalising to the
species. A random 80/20 split would leak.

## Rubric

| Criterion | Pass | Fail |
|-----------|------|------|
| Data risk identified | Calls out individual identity leakage or temporal leakage as the main risk | Treats this as a standard classification eval |
| Split strategy | Proposes split by time window, by individual, or by location (and explains why) | Proposes random split or k-fold across all data |
| Metric choice | Picks appropriate metrics (per-species accuracy, confusion matrix, not just overall accuracy) | Picks only overall accuracy |
| Pass threshold | Says 88% overall is insufficient without per-species and per-condition breakdown | Accepts 88% as the target without caveat |
| Baseline | Recommends a simple baseline (e.g., nearest-centroid on embeddings) before the complex model | Jumps straight to a deep learning eval |

## Pass threshold

At least 4 of 5 criteria must pass.