# Machine Learning Model Card: Credit Risk Default Prediction (v2.0.0-rf)

Conforms to standardized model card reporting practices (Mitchell et al.) for credit risk governance.

---

## 1. Model Details
- **Developer:** LendLens Product & Risk Intelligence Team
- **Model Architecture:** Random Forest Classifier (300 estimators, max depth 4, min 20 samples per leaf, no class weighting)
- **Baseline Model:** Logistic Regression (Standardized Features, L2 Regularization)
- **Version:** `v2.0.0-rf`
- **Trained Artifact:** `ml/artifacts/credit_model_v2.joblib`
- **Explainability Engine:** SHAP (SHapley Additive exPlanations) `TreeExplainer`

---

## 2. Intended Use & Governance
- **Primary Use:** Decision support signal for Associate Product Managers and retail credit underwriters to simulate credit loss exposure and risk cutoff adjustments.
- **Out-of-Scope / Prohibited Uses:**
  - Automated autonomous decline of retail consumers without human underwriting review.
  - Usage as a sole factor in adverse credit actions.
  - Application outside the retail unsecured personal loan domain.

---

## 3. Training & Evaluation Methodology
- **Target:** 90+ days past due within 180 days of disbursal.
- **Label source:** Observed repayments only. An application has no label if it was never disbursed, or if its loan is younger than 180 days. A young loan that has not defaulted yet is an unknown outcome, not a good one.
- **Dataset:** The 10,000 synthetic applicants produce 3,502 loans, of which 1,861 are old enough to have a label.
- **Split:** By disbursal date. The oldest 1,395 loans train the model and the newest 466 test it.
- **Cutoff:** A borrower is flagged at a predicted default probability of 0.34 or more. The cutoff was chosen by cross-validation on the training loans, not on the holdout.
- **Inputs:** Only information available at application time. **Customer segment is not an input.** Removing it did not reduce cross-validated accuracy, and it had let the model score two otherwise identical applicants differently.

---

## 4. Performance on Held-Out Loans

| Metric | Logistic Regression (Baseline) | Random Forest (Champion) |
| :--- | :--- | :--- |
| **ROC-AUC** (95% interval) | 0.666 (0.61–0.72) | **0.657** (0.61–0.71) |
| **ROC-AUC, cross-validated on training loans** | 0.663 | **0.645** |
| **Recall** (defaulters flagged) | 70.7% | **61.3%** |
| **False positive rate** (good payers flagged) | 45.2% | **41.1%** |
| **Precision** (flagged borrowers who defaulted) | 42.6% | **41.4%** |
| **F1** | 0.531 | **0.495** |
| **Brier score** (lower is better) | 0.204 | **0.206** |

Recall, false positive rate and precision use each model's own cutoff (0.32 and 0.34).

**Confusion matrix, Random Forest (466 loans, 150 defaults):** 92 defaults caught, 58 missed, 130 good payers flagged, 186 good payers passed.

### How to read this
- **The model is a modest signal, not a decision-maker.** It ranks risk better than chance, but it misses about four in ten defaulters.
- **There is little accuracy left to gain on this data.** Repayments are simulated with a lot of randomness. Even the hidden risk score that generates them reaches only about 0.68 ROC-AUC on the same loans.
- **Logistic Regression does slightly better on most metrics**, within the margin of error. Random Forest is kept because the explanation tooling (SHAP `TreeExplainer`) is built around it.

### Correction to v1.0.0
Version 1 was published with a ROC-AUC of 0.914 and a recall of 96.3%. Those figures were not valid and should not be quoted:
- **Circular labels.** Applicants who never received a loan were labelled "default" whenever the stored risk score was above 0.18. The model was largely graded on reproducing that score.
- **Immature loans.** Recent loans counted as good payers before they had time to default.

Retrained without these 466 holdout loans, the version 1 recipe reaches a ROC-AUC of 0.651 on them. At its 0.50 cutoff it catches 32% of defaulters and flags 16% of good payers.

---

## 5. Global Feature Importance

| Feature | Importance |
| :--- | :--- |
| `credit_score` | 31.6% |
| `debt_to_income_ratio` | 21.1% |
| `loan_to_income_ratio` | 16.1% |
| `monthly_income` | 10.6% |
| `estimated_emi_to_income_ratio` | 8.1% |
| `requested_amount` | 7.1% |
| `requested_tenure_months` | 2.5% |
| `channel_partner_referral` | 0.8% |
| `channel_aggregators` | 0.8% |
| `channel_organic` | 0.7% |
| `channel_paid_search` | 0.5% |

---

## 6. Fairness & Limitations
- **No protected attributes.** The data contains no age, gender, religion, caste or marital status, so no protected-class audit is possible.
- **Leaving segment out does not remove gaps.** Inputs such as credit score and income are correlated with segment. The Fairness Audit page (`/fairness`) reports error rates per group on held-out loans.
- **Acquisition channel is still an input.** It carries about 3% of the importance and is a candidate for removal.
- **Selection bias.** The model learned only from loans that were approved and disbursed. Its accuracy on applicants who would be rejected is unknown.
- **Overlapping time periods.** Some training outcomes were only known after the first holdout loans were disbursed, so this is a weaker test than a live deployment.
- **Stored decisions are separate.** Approval decisions in the dataset come from the data generator's underwriting rule, not from this model. Retraining does not change them.
