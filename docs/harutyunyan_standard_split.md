# 하루뚜난 표준 분할 (Harutyunyan Standard Split) 정의서

**버전**: v1.1 (2026-08-31) / **기준 코호트**: `conf/cohort/harutyunyan_ihm.yaml`  
**구성 원문**: Harutyunyan et al., *Multitask Learning and Benchmarking with Clinical Time Series Data*, Sci Data 2019; `mimic3-benchmarks/extract_subjects.py` + `create_in_hospital_mortality.py`  
**산출물**: `data/stay_fold_harutyun_ihm.parquet` + `data/subject_split_harutyun_ihm_seed0.json` (단일 70/15/15, `seed 0`)

## 1. 명명
- **표준 코호트**: `harutyunyan_ihm` (IHM 태스크용 하루뚜난 전역+태스크 필터)
- **표준 분할**: `harutyunyan_standard_split` — 코호트 + 아래 **순수 subject-disjoint**를 합친 실험 표준

## 2. 정의 (원 논문과 동일)
| 구분 | 규칙 | 파라미터 | 출처 |
|---|---|---|---|
| 전실 | `first_careunit == last_careunit` (전이 없음) | `harutyunyan_ihm.yaml:23 no_transfers:true, transfers_file: icustays.csv.gz` | `extract_subjects.remove_icustays_with_transfers` |
| 입원당 | HADM당 ICU 입실 정확히 1건 | `single_stay_per_admission:true` | `filter_admissions_on_nb_icustays(1,1)` |
| 연령 | ≥18세 (결측 <0 → 90 보존) | `min_age:18, age_missing_to:90` | `filter_icustays_on_age(18, inf)` |
| LOS | ICU LOS ≥ 48h | `min_los_hours:48` | `create_in_hospital_mortality.py: los<48 → skip` |
| 측정 | 첫 48h 내 최소 1회 관측 | feature 집계단 `mask==1` 존재 | `create_in_hospital_mortality.py: no events → skip` |
| subject | **모두 허용** (`single_stay_per_subject:false`) — 한 환자의 여러 입원을 개별 스테이로 포함 | — | 원 논문은 subject 제한 없음 |
| 분할 | **순수 subject-disjoint**: 같은 `subject_id`는 train/val/test 중 정확히 하나에만 (구 `multi→train` 강제 없음) | `seed 0, subject_id permutation` | `mimic3-benchmarks/create_train_test.py` 정신. `build_subject_split_disjoint.py:38` `sub_folds==1` Assertion |
| 비율 | 단일 `70/15/15` (train/val/test) — `seed 0`으로 재현 | `conf/split/harutyunyan_standard.yaml` | — |
| 라벨 | `mortality_static48h.parquet` `y = max(tgt_cur_death)` (ICU 48h IHM) | — | PRISM 기준 |
| 피처 | 1h bin 균등 지터 (1-SKILL, `value==1`만) | `value×17 + mask×17 = 36` | `experiments/decompensation/data/features.parquet` |

면제: 사전학습 시에도 LOS48 하한은 유지 (val/test와 분포 일치), 입원당 1stay 필터는 표준에선 유지. `spc_pretrain.yaml`은 사전학습 한정으로 입원당 필터를 풀고 subject 단위 차단으로만 운영한다.

## 3. 검증 (필터 후 `mortality_static48h.parquet = 35,843 stays / 30,823 subjects`)
- `hadm_id`당 stay 복수 0, `first_careunit != last_careunit` 0 (전실 0)
- 단일 분할 `70/15/15 pure subject-disjoint`(seed0):
  - train `25,051 stays / 21,576 subjects`, val `5,387 / 4,623`, test `5,405 / 4,624`
  - 사망률 `13.20%` 전체 → train `13.38%` val `12.73%` test `12.80%` (기존 multi→train 강제땐 `12.95/14.51/13.55%`로 편향, multi군 `8.46%` vs single `14.68%` 차이 때문)
  - 재입원 간격(다중 환자 `3,529명`, `5,020 gaps`): 최소 2.85일 / 평균 513.8일 / 중앙 167일 / 최대 4,877일

## 4. 재현 & 검증 (seed 0)
- 재생성: `python scripts/build_subject_split_disjoint.py --mort-parquet $MORT --out-dir data --seed 0 --train 0.70 --val 0.15 --test 0.15` → `stay_fold_harutyun_ihm.parquet` (md5 `1edbef..`) + `subject_split_harutyun_ihm_seed0.json`
- 검증: `df.groupby('subject_id')['fold'].nunique().eq(1).all()` (pure subject-disjoint) + `hadm_id` 단일·전실 0 확인 — `build_subject_split_disjoint.py:38` Assertion.

## 5. 사용법 & 스키마
```bash
# 단일 70/15/15 (보고 기본, run.py는 cfg.split.stay_fold 자동 사용)
$VENV experiments/ehr-spc/run.py cohort=harutyunyan_ihm split=harutyunyan_standard finetune.epochs=30
# 재현 (seed 0)
$VENV scripts/build_subject_split_disjoint.py --mort-parquet $MORT --out-dir data --seed 0 --train 0.70 --val 0.15 --test 0.15
```
- **스키마**: `stay_fold_harutyun_ihm.parquet` = `stay_id:int64 / subject_id:int64 / fold:int64` (0=train/1=val/2=test). `subject_split_harutyun_ihm_seed0.json` = `{seed, train/val/test, fold:{str(subject_id): int}}`
- **Hydra**: `conf/split/harutyunyan_standard.yaml` (`seed 0`)이 기본. `experiments/ehr-spc/conf/config.yaml:8` `split: harutyunyan_standard` → `cfg.split.stay_fold`.

## 6. 변경 이력
- v1.1 (2026-08-31): 5-fold 제거, **단일 70/15/15(`seed 0`)만 표준**으로 일원화.
- v1.0 (2026-08-29): `stay_fold_multi`* → `pure subject-disjoint`로 전환 (전실 파일 실제 지정 + permutation 검증). `spc_pretrain.yaml`은 기존 `harutyunyan_ihm`에서 `single_per_admission`만 `false`로 푼 파생으로 분리 유지.
