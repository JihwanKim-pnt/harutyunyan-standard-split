# 하루뚜난 표준 코호트 & 분할 (Harutyunyan Standard Cohort & Split)

MIMIC-IV `harutyunyan_ihm`(IHM) 코호트와 **순수 subject-disjoint** 분할을 동일하게 재현하기 위한 최소 리포입니다. 원 논문(`Harutyunyan et al., Sci Data 2019, mimic3-benchmarks`)과 동일한 필터·스킵·비율로, 이후 SPC/TCF 등 모든 모델의 테스트를 이 표준으로 통일합니다.

## 무엇이 표준인가
- **코호트** `conf/cohort/harutyunyan_ihm.yaml` — 전실 없음(`first==last`), HADM당 ICU 1건, `age≥18`, `LOS≥48h`, 첫 48h 내 관측 존재. 상세 정의·근거는 `docs/harutyunyan_standard_split.md`.
- **분할** `conf/split/harutyunyan_standard.yaml` — **순수 subject-disjoint**(같은 `subject_id`는 train/val/test 중 하나에만, `multi→train` 강제 없음), `seed 0`, `subject_id permutation` 후 `np.array_split`. 단일 `70/15/15`, 5-fold `20×5` 공통 원리.
- **산출물** `data/` — `stay_fold_harutyun_ihm.parquet`(25 051/5 387/5 405 stays, seed0) + `stay_fold_harutyun_ihm_5fold.parquet`(7 k×5) + `subject_split*.json`. 스키마: `stay_id:int64 / subject_id:int64 / fold:int64` (단일 0=train/1=val/2=test, 5-fold 0..4). md5 `1edbef..`/`aaab52..`, 전체 35 843 stays / 30 823 subjects / 전체 13.20%.

## 재현 (원천부터)
```bash
# 의존: python 3.10+, pandas, numpy, pyarrow
# 원천 라벨 (PRISM 산출, 35,843 stays) — 로컬 경로 예시, 또는 동일 라벨 parquet로 대체 가능
MORT=/home/hwan/git_archives/experiment_config/experiments/in_hospital_mortality/data/mortality_static48h.parquet

# 단일 70/15/15
python scripts/build_subject_split_disjoint.py --mort-parquet $MORT --out-dir data --seed 0 --train 0.70 --val 0.15 --test 0.15
# 5-fold 20×5
python scripts/build_harutyunyan_5fold.py --mort-parquet $MORT --out-dir data --seed 0 --folds 5

# 검증: 각 subject가 정확히 하나의 fold에만
python -c "import pandas as pd; df=pd.read_parquet('data/stay_fold_harutyun_ihm.parquet'); assert (df.groupby('subject_id')['fold'].nunique()==1).all(); print('OK', df['fold'].value_counts().to_dict())"
```

## 사용
```python
import pandas as pd
fold = pd.read_parquet("data/stay_fold_harutyun_ihm.parquet")  # or stay_fold_harutyun_ihm_5fold.parquet
train_stays = fold[fold.fold==0]["stay_id"]  # 단일: 0=train, 1=val, 2=test
# Hydra 예: experiments/ehr-spc에서 split: harutyunyan_standard 로 지정 시 cfg.split.stay_fold 자동 사용
```

## 버전
- v1.0 (2026-08-29): 전실 필터 실제 경로 지정, `multi→train` 강제 제거 → 순수 subject-disjoint, md5 고정. 변경 이력은 `docs/harutyunyan_standard_split.md` §6.
