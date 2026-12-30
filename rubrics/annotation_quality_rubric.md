
# AURA — Annotation Quality Rubric

Version: 1.0.0
Status: Initial Evaluation Framework
Domain: AI Data Quality Assurance
Supported Languages: English and Hindi

---

## 1. Objective

This rubric defines a standardized framework for
evaluating the quality, accuracy, completeness,
and consistency of annotated AI training data.

The framework supports human reviewers,
data annotation specialists, quality analysts,
and AI training teams.

## 2. Supported Annotation Tasks

- Text classification.
- Sentiment annotation.
- Named entity recognition.
- OCR transcription.
- Audio transcription.
- Image classification.
- Bounding box annotation.
- Image segmentation.
- LLM response ranking.
- RLHF preference evaluation.
- Dataset validation.

## 3. Core Evaluation Dimensions

| ID | Dimension | Weight |
|---|---|---:|
| AC | Annotation Accuracy | 30% |
| GF | Guideline Compliance | 25% |
| CP | Completeness | 15% |
| CS | Consistency | 15% |
| DI | Data Integrity | 10% |
| FM | Formatting Quality | 5% |
| | Total | 100% |

These weights are proposed defaults and may
be adjusted for specific annotation tasks.

## 4. Scoring Scale

| Score | Rating | Definition |
|---|---|---|
| 5 | Excellent | Fully satisfies the evaluation criteria |
| 4 | Good | Minor issues with limited impact |
| 3 | Acceptable | Noticeable issues requiring correction |
| 2 | Poor | Significant annotation errors |
| 1 | Unacceptable | Fails the primary evaluation criteria |
| N/A | Not Applicable | Dimension does not apply |
| UNV | Unverified | Insufficient evidence for evaluation |

## 5. Dimension-Specific Criteria

### 5.1 Annotation Accuracy (30%)

Evaluate whether annotations correctly represent
the underlying source material.

| Score | Criteria |
|---|---|
| 5 | All material annotations are correct |
| 4 | Minor inaccuracies with limited impact |
| 3 | Multiple errors but data remains partially usable |
| 2 | Significant labeling or interpretation errors |
| 1 | Fundamentally incorrect annotations |

Evaluation checks:

- Incorrect labels.
- Incorrect entity boundaries.
- Incorrect classifications.
- Misinterpretation of source material.
- Unsupported annotation decisions.

### 5.2 Guideline Compliance (25%)

Evaluate whether annotations follow the
applicable project instructions.

| Score | Criteria |
|---|---|
| 5 | Fully follows annotation guidelines |
| 4 | Minor non-essential deviation |
| 3 | Partial guideline compliance |
| 2 | Significant guideline violations |
| 1 | Fails primary annotation requirements |

### 5.3 Completeness (15%)

Evaluate whether all required annotation
elements are present.

| Score | Criteria |
|---|---|
| 5 | All required annotations are present |
| 4 | Minor omission |
| 3 | Multiple non-critical omissions |
| 2 | Major required annotations are missing |
| 1 | Annotation is substantially incomplete |

### 5.4 Consistency (15%)

Evaluate whether equivalent examples receive
equivalent annotations under the same guidelines.

| Score | Criteria |
|---|---|
| 5 | Consistent annotation decisions |
| 4 | Minor inconsistency |
| 3 | Noticeable inconsistencies |
| 2 | Frequent conflicting decisions |
| 1 | No reliable annotation consistency |

Consistency should be assessed across comparable
examples rather than assumed from a single record.

### 5.5 Data Integrity (10%)

Evaluate structural validity and preservation
of source information.

| Score | Criteria |
|---|---|
| 5 | Valid and complete data structure |
| 4 | Minor structural issue |
| 3 | Correctable data integrity problems |
| 2 | Significant missing or corrupted information |
| 1 | Invalid or unusable data |

Evaluation checks:

- Missing required fields.
- Invalid data types.
- Duplicate records.
- Corrupted values.
- Invalid annotation identifiers.
- Unauthorized source modifications.

### 5.6 Formatting Quality (5%)

Evaluate compliance with required output
format and annotation conventions.

| Score | Criteria |
|---|---|
| 5 | Correct formatting throughout |
| 4 | Minor formatting issue |
| 3 | Multiple correctable formatting errors |
| 2 | Significant format violations |
| 1 | Output format is unusable |

---

## 6. Task-Specific Evaluation Frameworks

### 6.1 Text Annotation

Evaluate:

- Label correctness.
- Entity identification.
- Entity boundary accuracy.
- Contextual interpretation.
- Classification consistency.
- Handling of ambiguous examples.

Recommended metrics:

- Accuracy.
- Precision.
- Recall.
- F1 score.

Metrics must be selected according to the
annotation task and label distribution.

### 6.2 OCR Quality Evaluation

Evaluate extracted text against the original
image or verified reference transcription.

Review:

- Character substitutions.
- Missing characters.
- Additional characters.
- Missing words.
- Incorrect punctuation.
- Reading order.
- Line break preservation.
- Script-specific character errors.

Hindi OCR checks:

- Devanagari character accuracy.
- Matra placement.
- Conjunct consonants.
- Anusvara and chandrabindu.
- Nukta preservation.
- Word boundary accuracy.

Recommended metrics:

Character Error Rate (CER):

CER = (S + D + I) / N

Where:

- S = Character substitutions.
- D = Character deletions.
- I = Character insertions.
- N = Characters in the reference text.

Word Error Rate (WER):

WER = (S + D + I) / N

For WER, operations and reference length
are measured at the word level.

Lower error rates indicate better alignment
with the reference transcription.

CER and WER may exceed 100% when insertions
are sufficiently numerous.

Text normalization rules must be documented
before calculating error rates.

### 6.3 Audio Transcription Quality

Evaluate transcription against the original
audio or a verified reference.

Review:

- Word accuracy.
- Missing speech.
- Inserted speech.
- Speaker identification.
- Unintelligible speech handling.
- Overlapping speech.
- Non-speech event annotation.
- Language-specific transcription rules.

For verbatim transcription tasks:

- Preserve fillers.
- Preserve repetitions.
- Preserve false starts.
- Preserve stutters where required.
- Do not silently correct grammar.
- Do not invent unclear words.
- Do not complete interrupted speech.

Use the project-specific conventions for
speaker labels, overlap markers, timestamps,
and unintelligible speech.

Recommended metrics:

- Word Error Rate.
- Character Error Rate.
- Speaker attribution accuracy.
- Guideline compliance rate.

### 6.4 Image Annotation Quality

Evaluate:

- Object identification.
- Class label correctness.
- Bounding box placement.
- Object coverage.
- Missing objects.
- Duplicate annotations.
- Segmentation boundary accuracy.
- Occlusion handling.

Intersection over Union (IoU):

IoU = Intersection Area / Union Area

IoU ranges from 0 to 1 when the union
area is greater than zero.

Higher IoU indicates greater spatial overlap
between predicted and reference annotations.

IoU thresholds must be defined according
to the specific annotation task.

Empty-mask handling must be explicitly
defined by the evaluation protocol.

### 6.5 RLHF and Response Ranking

Evaluate whether preference judgments
follow the specified ranking criteria.

Review:

- Factual accuracy.
- Instruction following.
- Relevance.
- Helpfulness.
- Reasoning quality.
- Safety.
- Linguistic quality.
- Justification quality.

Reviewers should:

- Compare responses against the same prompt.
- Apply consistent preference criteria.
- Provide evidence-based explanations.
- Avoid unsupported assumptions.
- Avoid personal preference bias.
- Use tie labels when permitted.
- Escalate ambiguous comparisons.

### 6.6 Dataset Validation

Evaluate:

- Required field completeness.
- Schema compliance.
- Duplicate detection.
- Valid label values.
- Record identifier uniqueness.
- Data type correctness.
- Source and annotation alignment.
- Missing value handling.

Dataset validation identifies structural
problems but does not independently
guarantee semantic correctness.

---

## 7. Inter-Annotator Agreement

Inter-annotator agreement measures consistency
between independent annotation decisions.

### 7.1 Percentage Agreement

Agreement = (Matching Decisions / Total Decisions) * 100

Example:

- Total comparable decisions: 100
- Matching decisions: 85

Percentage Agreement = 85%

Percentage agreement does not account
for agreement expected by chance.

### 7.2 Cohen's Kappa

Cohen's Kappa measures agreement between
two annotators beyond chance agreement.

Kappa = (Po - Pe) / (1 - Pe)

Where:

- Po = Observed agreement.
- Pe = Expected agreement by chance.

A value of 1 indicates perfect agreement.

A value of 0 indicates agreement equivalent
to chance expectations.

Negative values indicate agreement below
chance expectations.

Kappa is undefined when Pe equals 1.

### 7.3 Additional Agreement Metrics

Depending on the annotation design:

- Fleiss' Kappa for suitable multi-rater tasks.
- Krippendorff's Alpha for supported measurement
  levels and incomplete annotation designs.

Agreement metrics must be interpreted
with label distribution, task ambiguity,
sample size, and reviewer guidelines.

High agreement does not necessarily
establish annotation correctness.

---

## 8. Weighted Scoring Method

For each applicable and verified dimension:

Weighted Contribution = (Score / 5) * Weight

Overall Score =

100 * Sum of Weighted Contributions
    / Sum of Included Weights

The final score ranges from 20 to 100
under the defined 1-to-5 scoring scale.

N/A dimensions are excluded from scoring.

UNV dimensions are excluded from provisional
scoring and reported separately.

If no dimensions can be evaluated,
return an insufficient-evidence status.

## 9. Quality Classification

| Overall Score | Classification |
|---|---|
| 90-100 | Excellent |
| 75 to below 90 | Good |
| 60 to below 75 | Acceptable |
| 40 to below 60 | Poor |
| 20 to below 40 | Unacceptable |

These thresholds are initial proposed defaults.

## 10. Critical Error Override

Confirmed critical or task-critical errors
must override numerical acceptance decisions.

Examples:

- Incorrect primary classification.
- Exposure of confidential information.
- Corrupted mandatory annotation fields.
- Missing task-critical labels.
- Demonstrably fabricated source content.

Preserve the numerical score and record
the failure reason separately.

## 11. Evaluation Example

Task: Sentiment Classification

Source Text:

"The product works perfectly and I am
very satisfied with the purchase."

Reference Label: Positive

Submitted Label: Negative

### Dimension Scores

| Dimension | Score |
|---|---:|
| Annotation Accuracy | 1 |
| Guideline Compliance | 5 |
| Completeness | 5 |
| Consistency | N/A |
| Data Integrity | 5 |
| Formatting Quality | 5 |

For this synthetic example, guideline
compliance refers to the required annotation
procedure and permitted label format.

Consistency cannot be established from
a single record.

### Weighted Calculation

Included Weights = 85

Weighted Contributions = 61

Overall Score = (61 / 85) * 100

Overall Score = 71.76

### Error Analysis

Category: Incorrect Classification

Severity: Major

Evidence: The submitted negative label
contradicts the positive sentiment expressed
in the source text.

### Final Disposition

FAIL — Primary classification is incorrect.

## 12. Reviewer Output Format

Each evaluation should include:

- Record ID.
- Annotation task type.
- Source data.
- Reference annotation, if available.
- Submitted annotation.
- Dimension-level scores.
- Error category.
- Error severity.
- Supporting evidence.
- Overall quality score.
- Final disposition.
- Correction recommendation.

## 13. Quality Assurance Workflow

1. Review applicable annotation guidelines.
2. Validate input and annotation structure.
3. Compare annotation with source evidence.
4. Evaluate task-specific quality criteria.
5. Record identified errors.
6. Assign dimension-level scores.
7. Calculate weighted quality score.
8. Apply critical error overrides.
9. Escalate unresolved cases.
10. Generate quality report.

## 14. Responsible Data Handling

- Protect confidential source material.
- Avoid exposing personal information.
- Use authorized evaluation datasets.
- Document annotation decisions.
- Preserve original source information.
- Maintain traceable quality records.
- Distinguish verified errors from uncertainty.
- Avoid fabricated quality measurements.

## 15. Limitations

This rubric is an initial evaluation framework.

Scoring weights, acceptance thresholds,
and reviewer agreement targets require
empirical validation.

Different annotation tasks may require
specialized evaluation criteria.

Automated metrics support human review
but do not replace expert judgment.

---

Maintained as part of the AURA project.
