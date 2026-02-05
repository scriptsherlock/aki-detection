# SWEMLS Coursework 1 - Training

This repository contains the solution for coursework 1 for Software Engineering for Machine Learning Systems on training a model for detecting Acute Kidney Injury (AKI) from the given dataset.

## Description

The model takes as input a dataset of patient blood test results, including serum creatinine values (with the test date), along with demographic variables such as age and sex. Using these inputs (and derived features based on creatinine history), it predicts whether the patient develops acute kidney injury (AKI) as a binary outcome (yes/no).

The model used for this task is a [LightGBM classifier](https://lightgbm.readthedocs.io/en/latest/pythonapi/lightgbm.LGBMClassifier.html). Gradient boosting techniques are well-suited to tabular data as they efficiently model complex data structure, including nonlinearity and high-order interactions [[1]](https://pmc.ncbi.nlm.nih.gov/articles/PMC6511546/). Further, prior work on predicting acute kidney injuries have reported strong performance using LightGBM-based methods [[2]](https://www.nature.com/articles/s41467-024-55629-5).  

The features for the classfier are referenced from the [NHS endorsed AKI algorithm](https://www.england.nhs.uk/akiprogramme/aki-algorithm/). 

Additionally, this approach tunes the classification threshold to maximize the F3 score on validation data (rather than using the default threshold of 0.5) to increase sensitivity to "at-risk" cases. This is enabled by LightGBM’s `predict_proba`, which returns class probabilities, to compare the positive-class probability against a chosen threshold to obtain the final label.

For evaluation, the Stratified K-Fold method is used, because the dataset is class-imbalanced (approximately 4:1 negative-to-positive). Stratified K-fold preserves the ratio within each individual fold, to retain the nature of the dataset and evaluate the models performance with more accuracy. 

![counts per class](image.png)

## Requirements

- Python : `3.12.3`
- Dependencies:
    - `numpy` : numerical operations (arrays, threshold search)
    - `pandas` : data handling (CSV I/O, date parsing, feature engineering)
    - `scikit-learn` : evaluation (Stratified K-Fold CV, F3 metric)
    - `lightgbm` : model training (LGBMClassifier, predict_proba)

## How to run 

Docker: 

```
docker build -t swemls-coursework1 .
docker run -v ${PWD}:/data swemls-coursework1
```

## References

1. Zhang Z, Zhao Y, Canes A, Steinberg D, Lyashevska O; written on behalf of AME Big-Data Clinical Trial Collaborative Group. Predictive analytics with gradient boosting in clinical medicine. Ann Transl Med. 2019 Apr;7(7):152. doi: 10.21037/atm.2019.03.29. PMID: 31157273; PMCID: PMC6511546.
2. Zhang, Y., Xu, D., Gao, J. et al. Development and validation of a real-time prediction model for acute kidney injury in hospitalized patients. Nat Commun 16, 68 (2025). https://doi.org/10.1038/s41467-024-55629-5