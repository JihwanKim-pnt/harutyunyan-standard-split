#!/usr/bin/env python
"""Build PURE subject-disjoint 70/15/15 split (Harutyunyan standard).

seed=0으로 reproducible하게 동일한 분할을 재현합니다.
- multi→train 강제 없음 (순수 subject-disjoint)
- multi-stay 환자도 val/test에 비례 배정
- np.random.default_rng(seed) permutation → np.array_split(3)
- 검증: subject_disjoint Assertion (각 subject는 정확히 하나의 fold에만)
"""
import argparse, json
import pandas as pd
import numpy as np
from pathlib import Path

DEFAULT_MORT = "/home/hwan/git_archives/experiment_config/experiments/in_hospital_mortality/data/mortality_static48h.parquet"

def main():
    p = argparse.ArgumentParser(description="Harutyunyan standard split: pure subject-disjoint 70/15/15")
    p.add_argument("--mort-parquet", default=DEFAULT_MORT, help="mortality_static48h.parquet 경로")
    p.add_argument("--out-dir", default="data", help="출력 디렉토리 (repo/data)")
    p.add_argument("--seed", type=int, default=0, help="재현용 시드 (numpy RNG seed)")
    p.add_argument("--train", type=float, default=0.70)
    p.add_argument("--val", type=float, default=0.15)
    p.add_argument("--test", type=float, default=0.15)
    args = p.parse_args()

    df = pd.read_parquet(args.mort_parquet, columns=["stay_id", "subject_id"])
    subs = np.array(sorted(df["subject_id"].unique()))
    rng = np.random.default_rng(args.seed)
    perm = rng.permutation(len(subs))
    n_tr = int(len(perm) * args.train)
    n_va = int(len(perm) * args.val)

    fold = {}
    for idx in perm[:n_tr]:
        fold[subs[idx]] = 0
    for idx in perm[n_tr:n_tr + n_va]:
        fold[subs[idx]] = 1
    for idx in perm[n_tr + n_va:]:
        fold[subs[idx]] = 2

    df["fold"] = df["subject_id"].map(fold)

    # 검증: subject-disjoint
    assert df.groupby("subject_id")["fold"].nunique().eq(1).all(), "subject leak!"
    for a, b in [(0,1),(0,2),(1,2)]:
        sa = set(df[df.fold==a]["subject_id"])
        sb = set(df[df.fold==b]["subject_id"])
        assert sa.isdisjoint(sb), f"fold {a}/{b} overlap!"
    print(f"[{args.seed}] stays={len(df)} subjects={df['subject_id'].nunique()}")
    for f in range(3):
        sub = df[df.fold==f]
        print(f"  fold {f}: {len(sub):5d} stays {sub['subject_id'].nunique():5d}")

    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    df[["stay_id","subject_id","fold"]].to_parquet(out / "stay_fold_harutyun_ihm.parquet", index=False)
    with open(out / "subject_split_harutyun_ihm_seed0.json", "w") as fh:
        json.dump({"seed": args.seed, "train": args.train, "val": args.val, "test": args.test,
                   "split": "pure_subject_disjoint", "fold": {str(k): int(v) for k,v in fold.items()}}, fh)
    print(f"[saved] {out}/stay_fold_harutyun_ihm.parquet")
    print(f"[saved] {out}/subject_split_harutyun_ihm_seed0.json")

if __name__ == "__main__":
    main()
