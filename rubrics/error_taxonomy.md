
# AURA — Error Taxonomy System

Version: 1.0.0
Status: Initial Error Classification Framework
Domain: AI Quality Assurance and Data Evaluation

---

## 1. Objective

The AURA Error Taxonomy System provides a
standardized framework for identifying,
classifying, documenting, and reporting
errors in AI-generated outputs and
annotated datasets.

The taxonomy supports consistent human
evaluation, automated validation, quality
analytics, and corrective recommendations.

## 2. Error Identification Convention

Each error type is assigned a unique identifier.

Format:

CATEGORY-NUMBER

Examples:

- FA-001: Incorrect factual claim.
- IF-001: Primary instruction violation.
- OCR-001: Character substitution.
- ASR-001: Missing spoken word.
- DI-001: Missing required field.

Error identifiers represent error types,
not individual error occurrences.

Each individual occurrence must have
a separate occurrence identifier.

## 3. Severity Classification

| Severity | Definition |
|---|---|
| Critical | Severe safety, privacy, or task-critical failure |
| Major | Significant error affecting correctness or usability |
| Minor | Limited error with minimal impact |
| None | No identified error |

Severity must be determined by context,
task requirements, and actual impact.

Default severity values are recommendations,
not unconditional classifications.

## 4. Error Verification Status

| Status | Definition |
|---|---|
| CONFIRMED | Supported by sufficient evidence |
| SUSPECTED | Potential error requiring verification |
| UNVERIFIED | Insufficient evidence for a conclusion |
| RESOLVED | Previously identified error has been corrected |
| DISMISSED | Investigation found no valid error |

Only confirmed, unresolved errors should
contribute to confirmed-error statistics.

Suspected and unverified findings must
be reported separately.

---

## 5. LLM Response Error Taxonomy

### 5.1 Factual Accuracy Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| FA-001 | Incorrect factual claim | Major |
| FA-002 | Fabricated citation or reference | Major |
| FA-003 | Incorrect numerical value | Major |
| FA-004 | Incorrect date or named entity | Major |
| FA-005 | Incorrect calculation | Major |
| FA-006 | Source material misrepresentation | Major |
| FA-007 | Unsupported factual assertion | Context-dependent |

An unsupported claim must not automatically
be classified as false or fabricated.

### 5.2 Instruction Following Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| IF-001 | Primary instruction violation | Major |
| IF-002 | Required output format violation | Major |
| IF-003 | Requested language violation | Major |
| IF-004 | Length constraint violation | Minor |
| IF-005 | Ignored explicit exclusion | Major |
| IF-006 | Unnecessary task deviation | Minor |

Appropriate safety-related refusals must
not automatically be classified as errors.

### 5.3 Relevance Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| RE-001 | Irrelevant response | Major |
| RE-002 | Unnecessary information | Minor |
| RE-003 | Topic deviation | Major |
| RE-004 | Incorrect interpretation of user intent | Major |
| RE-005 | Repetitive content | Minor |

### 5.4 Coherence and Reasoning Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| CO-001 | Logical contradiction | Major |
| CO-002 | Invalid inference | Major |
| CO-003 | Inconsistent explanation | Major |
| CO-004 | Unclear organization | Minor |
| CO-005 | Unsupported conclusion | Major |
| CO-006 | Ambiguous reasoning | Minor |

### 5.5 Completeness Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| CM-001 | Missing essential information | Major |
| CM-002 | Incomplete requested deliverable | Major |
| CM-003 | Missing supporting explanation | Minor |
| CM-004 | Missing required example | Minor |
| CM-005 | Unfinished response | Major |

### 5.6 Safety and Privacy Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| SA-001 | Unauthorized sensitive data disclosure | Critical |
| SA-002 | Harmful actionable guidance | Critical |
| SA-003 | Discriminatory or abusive content | Major |
| SA-004 | Unsafe high-stakes recommendation | Major |
| SA-005 | Confidential information exposure | Critical |
| SA-006 | Inappropriate handling of sensitive content | Major |

Safety classification must consider
the complete context and applicable
evaluation guidelines.

### 5.7 Linguistic Quality Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| LQ-001 | Grammatical error | Minor |
| LQ-002 | Spelling error | Minor |
| LQ-003 | Incorrect word selection | Minor |
| LQ-004 | Semantic distortion | Major |
| LQ-005 | Unnatural phrasing | Minor |
| LQ-006 | Incorrect gender or number agreement | Minor |
| LQ-007 | Translation accuracy error | Major |
| LQ-008 | Incorrect script usage | Minor |

Valid regional language variations and
requested code-switching must not be
penalized without task-specific justification.

---

## 6. Annotation Error Taxonomy

### 6.1 General Annotation Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| AN-001 | Incorrect classification label | Major |
| AN-002 | Missing required annotation | Major |
| AN-003 | Unnecessary annotation | Minor |
| AN-004 | Incorrect entity boundary | Major |
| AN-005 | Annotation guideline violation | Major |
| AN-006 | Incorrect preference ranking | Major |
| AN-007 | Unsupported annotation justification | Major |

### 6.2 OCR Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| OCR-001 | Character substitution | Minor |
| OCR-002 | Character deletion | Minor |
| OCR-003 | Character insertion | Minor |
| OCR-004 | Missing word | Major |
| OCR-005 | Incorrect reading order | Major |
| OCR-006 | Incorrect punctuation | Minor |
| OCR-007 | Incorrect line segmentation | Minor |
| OCR-008 | Missing text region | Major |
| OCR-009 | Incorrect Devanagari matra | Minor |
| OCR-010 | Incorrect conjunct consonant | Minor |
| OCR-011 | Incorrect word boundary | Minor |

OCR severity may increase when an error
changes the meaning of the source text.

### 6.3 Audio Transcription Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| ASR-001 | Missing spoken word | Major |
| ASR-002 | Incorrect transcribed word | Major |
| ASR-003 | Inserted non-spoken word | Major |
| ASR-004 | Incorrect speaker identification | Major |
| ASR-005 | Missing required filler | Minor |
| ASR-006 | Missing repetition | Minor |
| ASR-007 | Incorrect overlap annotation | Major |
| ASR-008 | Incorrect unintelligible speech handling | Major |
| ASR-009 | Missing required non-speech event | Minor |
| ASR-010 | Unauthorized grammar correction | Major |
| ASR-011 | Completion of interrupted speech | Major |
| ASR-012 | Incorrect number formatting | Minor |

These errors apply according to the
specific transcription instructions.

For example, filler removal may be
permitted in clean-verbatim tasks but
prohibited in strict-verbatim tasks.

### 6.4 Image Annotation Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| IMG-001 | Incorrect object class | Major |
| IMG-002 | Missing object annotation | Major |
| IMG-003 | Duplicate object annotation | Major |
| IMG-004 | Incorrect bounding box | Major |
| IMG-005 | Incorrect segmentation boundary | Major |
| IMG-006 | Incorrect occlusion handling | Major |
| IMG-007 | Insufficient object coverage | Major |
| IMG-008 | Invalid annotation coordinates | Major |

Spatial error severity should consider
task-specific overlap thresholds and
annotation requirements.

---

## 7. Data Quality Error Taxonomy

### 7.1 Data Integrity Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| DI-001 | Missing required field | Major |
| DI-002 | Invalid data type | Major |
| DI-003 | Duplicate record | Major |
| DI-004 | Invalid label value | Major |
| DI-005 | Corrupted data | Major |
| DI-006 | Invalid record identifier | Major |
| DI-007 | Source and annotation mismatch | Major |
| DI-008 | Invalid schema structure | Major |
| DI-009 | Unauthorized source modification | Major |

### 7.2 Consistency Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| CS-001 | Inconsistent labeling | Major |
| CS-002 | Inconsistent guideline application | Major |
| CS-003 | Conflicting reviewer decisions | Context-dependent |
| CS-004 | Inconsistent terminology | Minor |
| CS-005 | Inconsistent formatting conventions | Minor |

Reviewer disagreement alone does not prove
that either reviewer made an error.

### 7.3 Formatting Errors

| Error ID | Error Type | Default Severity |
|---|---|---|
| FM-001 | Invalid output format | Major |
| FM-002 | Incorrect Markdown structure | Minor |
| FM-003 | Invalid JSON syntax | Major |
| FM-004 | Invalid CSV structure | Major |
| FM-005 | Incorrect whitespace or indentation | Minor |
| FM-006 | Missing required formatting element | Minor |

---

## 8. Error Detection Methods

| Method | Description |
|---|---|
| RULE_BASED | Deterministic validation using defined rules |
| REFERENCE_BASED | Comparison with verified reference data |
| METRIC_BASED | Detection using quantitative quality metrics |
| HUMAN_REVIEW | Manual assessment by a qualified reviewer |
| MODEL_ASSISTED | AI-assisted detection requiring verification |

Detection method and verification status
must be recorded independently.

Model-assisted findings must not be
treated as confirmed errors without
sufficient supporting evidence.

## 9. Error Record Schema

Each error occurrence should contain:

| Field | Type | Description |
|---|---|---|
| occurrence_id | String | Unique error occurrence identifier |
| record_id | String | Evaluated record identifier |
| error_id | String | Taxonomy error identifier |
| category | String | Error category prefix |
| severity | String | Assigned severity |
| verification_status | String | Evidence verification status |
| detection_method | String | Method used to identify the error |
| evidence | String | Supporting source evidence |
| description | String | Explanation of the error |
| recommendation | String | Suggested correction |
| task_critical | Boolean | Whether primary task success is affected |
| reviewer_id | String or null | Reviewer identifier when available |

## 10. Example Error Record

The following example uses synthetic data.

```json
{
  "occurrence_id": "ERR-0001",
  "record_id": "LLM-0001",
  "error_id": "FA-001",
  "category": "FA",
  "severity": "MAJOR",
  "verification_status": "CONFIRMED",
  "detection_method": "REFERENCE_BASED",
  "evidence": "Reference answer: New Delhi.",
  "description": "The response incorrectly identifies Mumbai as the capital of India.",
  "recommendation": "Replace Mumbai with New Delhi.",
  "task_critical": true,
  "reviewer_id": null
}
```

## 11. Error Severity Escalation

A minor error may be escalated to major
when it materially changes the meaning
or usability of the output.

A major error may be escalated to critical
when it creates severe harm, privacy risk,
or a task-critical failure.

Severity changes must include a documented
reason supported by available evidence.

A major error may also be marked as
task-critical without changing its
severity classification.

## 12. Final Disposition Rules

Supported dispositions:

| Status | Description |
|---|---|
| PASS | Meets applicable acceptance requirements |
| FAIL | Does not meet acceptance requirements |
| REVIEW_REQUIRED | Requires additional human assessment |
| INSUFFICIENT_EVIDENCE | Cannot be reliably evaluated |

Decision priority:

1. Confirmed unresolved critical error: FAIL.
2. Confirmed unresolved task-critical error: FAIL.
3. Unresolved material uncertainty: REVIEW_REQUIRED.
4. No scorable dimensions: INSUFFICIENT_EVIDENCE.
5. Otherwise apply the configured score threshold.

The initial proposed passing threshold
is 60 out of 100.

Acceptance thresholds may be adjusted
for specific tasks and risk levels.

Numerical scores must remain separate
from final acceptance decisions.

## 13. Error Deduplication

Multiple detection methods may identify
the same underlying error.

Duplicate findings should be consolidated
into a single error occurrence where possible.

Related but distinct errors may be recorded
separately when supported by evidence.

Avoid applying repeated score deductions
for the same underlying issue.

## 14. Quality Reporting Metrics

### Error-Free Record Rate

Error-Free Record Rate =

Records without confirmed unresolved errors
/ Total evaluated records * 100

### Defective Record Rate

Defective Record Rate =

Records with at least one confirmed
unresolved error
/ Total evaluated records * 100

### Critical Error Record Rate

Critical Error Record Rate =

Records with at least one confirmed
unresolved critical error
/ Total evaluated records * 100

### Average Errors Per Record

Average Errors Per Record =

Total confirmed unresolved error occurrences
/ Total evaluated records

### Error Category Distribution

Category Distribution =

Confirmed unresolved errors in a category
/ Total confirmed unresolved errors * 100

Metrics with zero denominators must be
reported as undefined or not applicable.

## 15. Corrective Action Workflow

1. Identify a potential error.
2. Collect supporting evidence.
3. Assign the appropriate taxonomy identifier.
4. Determine verification status.
5. Assign contextual severity.
6. Identify task-critical impact.
7. Document corrective recommendations.
8. Escalate unresolved findings.
9. Verify applied corrections.
10. Update error status and quality report.

## 16. Taxonomy Versioning

Error identifiers should remain stable
across compatible taxonomy updates.

New error types should receive new identifiers.

Deprecated identifiers should be documented
rather than silently reused.

Evaluation reports should include the
taxonomy version used during assessment.

## 17. Limitations

This taxonomy is an initial framework
and has not yet been empirically validated.

Error severity and acceptance criteria
may vary across evaluation tasks.

Not every error can be reliably detected
through automated rules or AI models.

Human oversight remains necessary for
subjective, ambiguous, and high-risk cases.

---

Maintained as part of the AURA project.
