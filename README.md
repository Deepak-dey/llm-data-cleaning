# 🧹 LLM-Powered Data Cleaning Pipeline  
A fully automated data-cleaning system that converts natural-language instructions into executable Pandas code using an LLM (Llama2 via Ollama). The system safely processes CSV files, generates cleaned datasets, creates insight reports, and saves all artifacts for full traceability.

---

## 🚀 **What This System Does**
This project allows you to:

✔ Upload a CSV  
✔ Provide cleaning instructions in plain English  
✔ Automatically generate validated Python cleaning code via LLM  
✔ Execute the code safely (sandbox-like execution)  
✔ Get:  
- Cleaned CSV  
- JSON insights  
- PDF summary report  
- Metadata for the run  
- Logs for every action  
✔ Save everything in timestamped folders

This is a **production-style LLM + Data Engineering pipeline**.

---

## ✨ **Key Features**

### 🔹 1. Natural Language → Pandas Code  
Users write:  
> “Remove duplicates, fill missing age values, fix date format.”

LLM returns **pure Python code**, sanitized and validated automatically.

---

### 🔹 2. Safe Code Execution  
Includes safeguards:

- Forbidden pattern detection (`os`, `shutil`, `eval`, `exec`, etc.)  
- Syntax validation  
- Balanced bracket checks  
- Column validation  
- No reloading of CSV  
- Optional self-correction (can be enabled)

---

### 🔹 3. Automated Cleaning Workflow  
Performed after LLM execution:

- Normalize text fields  
- Capitalize names & cities  
- Validate email formats  
- Strip phone numbers  
- Force date conversions  
- Save cleaned CSV with `_cleaned.csv` suffix  

---

### 🔹 4. Insight & Report Generation  
`InsightGenerator` computes:

- Null count  
- Row & column stats  
- Outliers  
- Summary metrics  
- Data quality score  
- Integrity validation  

Outputs:

