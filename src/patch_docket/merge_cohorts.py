"""Merge independently observed GitHub CI outcome cohorts safely.

Supports accumulation across scheduled evaluation runs while preserving
provenance and removing duplicate SHA records. This is *not* bug ground truth.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path


def merge(files: list[Path]) -> dict:
    if not files:
        raise ValueError("Provide at least one observed CI evaluation file")
    by_key = {}
    conflicting = set()
    sources = []
    for file in files:
        data = json.loads(file.read_text(encoding="utf8"))
        if data.get("label") != "observed GitHub check-run outcome, NOT confirmed runtime bug":
            raise ValueError(f"Refusing incompatible label target from {file.name}")
        sources.append({"path":str(file),"sha256":hashlib.sha256(file.read_bytes()).hexdigest()})
        for item in data.get("samples",[]):
            if not isinstance(item,dict):continue
            key=(item.get("repo"),item.get("sha"))
            if not all(isinstance(v,str) for v in key):continue
            previous=by_key.get(key)
            if previous and previous.get("observed_ci_failure")!=item.get("observed_ci_failure"):
                conflicting.add(key)
            else:
                by_key.setdefault(key,item)
    for key in conflicting:
        by_key.pop(key,None)
    ordered=sorted(by_key.values(),key=lambda x:(x["repo"],x["sha"]))
    return {
        "schema_version":"1.0",
        "label":"observed GitHub check-run outcome, NOT confirmed runtime bug",
        "source_cohorts":sources,
        "duplicates_removed":sum(len(json.loads(f.read_text(encoding="utf8")).get("samples",[])) for f in files)-len(ordered)-len(conflicting),
        "conflicts_excluded":len(conflicting),
        "sample_count":len(ordered),
        "repositories":sorted({x["repo"] for x in ordered}),
        "samples":ordered,
        "warning":"Only observed upstream CI check outcomes; not confirmed code defects or SZZ training labels.",
    }


def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("files",nargs="+",type=Path)
    p.add_argument("--output",type=Path,default=Path("artifacts/evals/merged_ci_cohort.json"))
    args=p.parse_args(argv)
    output=merge(args.files)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(output,indent=2)+"\n",encoding="utf8")
    print(json.dumps({"sample_count":output["sample_count"],
                     "repositories":len(output["repositories"]),
                     "conflicts_excluded":output["conflicts_excluded"],
                     "output":str(args.output)}))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
