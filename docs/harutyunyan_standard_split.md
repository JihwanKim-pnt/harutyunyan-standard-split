# 하루뚜난 표준 분할 (Harutyunyan Standard Split) 정의서

**버전**: v1.0 (2026-08-29) / **기준 코호트**: `conf/cohort/harutyunyan_ihm.yaml`  
**구성 원문**: Harutyunyan et al., *Multitask Learning and Benchmarking with Clinical Time Series Data*, Sci Data 2019; `mimic3-benchmarks/extract_subjects.py` + `create_in_hospital_mortality.py`  
**산출물**: `design/ehr-spc/experiments/spc_pretrain/stay_fold_harutyun_ihm.parquet` + `subject_split_harutyun_ihm_seed0.json`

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
| 비율 | 단일 분할 `70/15/15` (train/val/test), 5-fold는 `20/20/20/20/20` (아래 §4) | `conf/split/harutyunyan_standard.yaml` | — |
| 라벨 | `mortality_static48h.parquet` `y = max(tgt_cur_death)` (ICU 48h IHM) | — | PRISM 기준 |
| 피처 | 1h bin 균등 지터 (1-SKILL, `value==1`만) | `value×17 + mask×17 = 36` | `experiments/decompensation/data/features.parquet` |

면제: 사전학습 시에도 LOS48 하한은 유지 (val/test와 분포 일치), 입원당 1stay 필터는 표준에선 유지. `spc_pretrain.yaml`은 사전학습 한정으로 입원당 필터를 풀고 subject 단위 차단으로만 운영한다.

## 3. 검증 (필터 후 `mortality_static48h.parquet = 35,843 stays / 30,823 subjects`)
- `hadm_id`당 stay 복수 0, `first_careunit != last_careunit` 0 (전실 0)
- 단일 분할 `70/15/15 pure subject-disjoint`(seed0):
  - train `25,051 stays / 21,576 subjects`, val `5,387 / 4,623`, test `5,405 / 4,624`
  - 사망률 `13.20%` 전체 → train `13.38%` val `12.73%` test `12.80%` (기존 multi→train 강제땐 `12.95/14.51/13.55%`로 편향, multi군 `8.46%` vs single `14.68%` 차이 때문)
  - 재입원 간격(다중 환자 `3,529명`, `5,020 gaps`): 최소 2.85일 / 평균 513.8일 / 중앙 167일 / 최대 4,877일

## 4. 5-fold 구성 (단일과 원리 동일, permutation은 독립)
- `subject_id` 전체(`30,823`)를 seed0 permutation을 `np.array_split(perm, 5)`로 5등분 — 폴드당 `6,164~6,165 subjects` / `7,080~7,223 stays`. 단일 70/15/15도 동일 seed/원리(70/15/15 비율로 동일 `perm` 분할)이나, cutoff 달라 `subject→fold` 값 자체는 상이 — 모두 **순수 subject-disjoint**임은 동일 (`build_harutyunyan_5fold.py:30` leak Assertion).
- 산출: `stay_fold_harutyun_ihm_5fold.parquet` (`fold 0..4`) + `subject_split_harutyun_ihm_5fold_seed0.json` (md5 `aaab52..`, 단일 `1edbef..`)
- 운용: CV 시 각 fold가 test 1회 (80/20), 혹은 `train 3 / val 1 / test 1`. Hydra 5-fold는 `cfg.split.stay_fold_5fold`로 지정.

### 5-fold 사망률 비교 (stay 기준, 35,843 stays / 전체 13.20%)

| fold | stays | subjects | multi-subj | mortality | pos | diff(전체) |
|---|---|---|---|---|---|---|
| 0 | 7,181 | 6,165 | 718 | **13.03%** | 936 | −0.16pp |
| 1 | 7,080 | 6,165 | 648 | **13.98%** | 990 | +0.78pp |
| 2 | 7,157 | 6,165 | 714 | **13.33%** | 954 | +0.13pp |
| 3 | 7,223 | 6,164 | 740 | **13.17%** | 951 | −0.03pp |
| 4 | 7,202 | 6,164 | 709 | **12.50%** | 900 | −0.70pp |
| 단일 70 | 25,051 | — | — | 13.38% | — | +0.18pp |
| 단일 15 val | 5,387 | — | — | 12.73% | — | −0.47pp |
| 단일 15 test | 5,405 | — | — | 12.80% | — | −0.40pp |

범위 `12.50~13.98%`(폭 1.48pp), 표준편차 `≈0.5pp` — subject-disjoint 랜덤이므로 fold간 균형良好, 단일 70/15/15와 동일 분포.

## 5. 사용법 & 스키마
```bash
# 단일 70/15/15 (보고 기본, run.py는 cfg.split.stay_fold 자동 사용)
$VENV experiments/ehr-spc/run.py cohort=harutyunyan_ihm split=harutyunyan_standard finetune.epochs=30
# 5-fold 교차 (파일은 이미 생성 — 재현 시)
$VENV design/ehr-spc/experiments/spc_pretrain/build_harutyunyan_5fold.py --seed 0 --folds 5
# 5-fold는 Hydra override로 사용: split.stay_fold_5fold 로 dataset이 fold 0..4를 읽도록 확장 필요
```
- **스키마**: `stay_fold*.parquet` = `stay_id:int64 / subject_id:int64 / fold:int64` (단일: 0=train/1=val/2=test, 5-fold: 0..4). `subject_split*.json` = `{seed, train/val/test or n_folds, fold:{str(subject_id): int}}`
- **재현**: `build_subject_split_disjoint.py --seed 0` (단일) / `build_harutyunyan_5fold.py --seed 0 --folds 5` (5-fold). cohort는 `conf/cohort/harutyunyan_ihm.yaml` (LOS48, `transfers_file` 교정됨).
- **Hydra**: `experiments/ehr-spc/conf/config.yaml:8` `split: harutyunyan_standard`가 기본. `run.py:55` `cfg.split.stay_fold`를 읽음(하드코딩 제거).

## 6. 변경 이력
- v1.0: `stay_fold_multi`* → `pure subject-disjoint`로 전환 (전실 파일 실제 지정 + permutation 검증). `spc_pretrain.yaml`은 기존 `harutyunyan_ihm`에서 `single_per_admission`만 `false`로 푼 파생으로 분리 유지.
