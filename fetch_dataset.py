"""下载 SWE-bench Verified（固定修订），存成 verified.json。用法: .venv/bin/python fetch_dataset.py"""
import json
from datasets import load_dataset

REV = "78f471bf655a3137b2e8a75af1501690ec009ec3"
ds = load_dataset("SWE-bench/SWE-bench_Verified", split="test", revision=REV)
json.dump([dict(r) for r in ds], open("verified.json", "w"))
print(len(ds), "rows")
