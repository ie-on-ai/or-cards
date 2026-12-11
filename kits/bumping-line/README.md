# 범핑 라인 합성 키트 (bumping-line)

웨이퍼 레벨 범핑(bumping)과 2층 RDL 라인 하나를 숫자로 적은 합성 데이터입니다. OR 트랙의 후속 카드 22와 25가 같은 라인을 공통 무대로 쓰도록 한 번 만들고 한 번 검사합니다. **모든 숫자는 가정한 값(합성값)이며 실제 라인의 값이 아닙니다.** 회사 데이터나 회사 이름은 들어 있지 않습니다. 아래 출처 세 건은 숫자가 아니라 규칙과 결과(무엇을 다시 해야 하는지)만 뒷받침합니다.

## 파일
- `line.json`: 라인 정의입니다. 단위는 키 이름 끝에 붙습니다(`_min` 분, `_h` 시간, `_wafers` 웨이퍼, `_lots` lot, `_lots_per_day` 하루 lot 수, `_kWh`, `_kWh_per_wafer`). 숫자를 담은 객체마다 `"source": "assumed"`가 있고, 규칙이나 결과를 출처에서 가져온 곳에는 `*_source` 또는 `*_rule`에 출처 키(`US8609526`, `US6647307`, `US6471845`)를 적었습니다.
- `check_kit.py`: 표준 라이브러리만 쓰는 검사 스크립트입니다. 단위가 없는 숫자, 0 이하의 값, 정수가 아닌 설비 대수, 합이 1이 아닌 제품 비중, 출처가 없거나 출처표에 없는 값, 없는 공정이나 설비군을 가리키는 경로, 경로에서 바로 이어지지 않는 q-time 구간, 출처 공식보다 큰 WIP 상한을 찾으면 실패(종료 상태 1)합니다. 통과하면 설비군별 가동률과 병목을 출력합니다.
- `README.md`: 이 문서입니다.

## 키트가 나타내는 것
한 lot은 웨이퍼 25장이고, 하루 18 lot을 투입합니다. 제품은 세 가지입니다.
- CUP(비중 0.5): Cu pillar 위에 Ni와 SnAg cap을 올린 범프. 경로 10단계: UBM sputter → PR coat → expose → develop → descum → 범프 도금(Cu/Ni/SnAg) → PR strip → UBM etch → reflow → 검사.
- SNB(비중 0.3): Ni barrier 위의 SnAg solder 범프. CUP와 같은 경로이고 도금만 Ni/SnAg입니다.
- RDL2(비중 0.2): 2층 Cu RDL을 올린 WLCSP. PI 층(coat → expose → develop → cure) 다음에 RDL 층(seed sputter → PR coat → expose → develop → descum → RDL Cu 도금 → PR strip → seed etch)을 두 번 반복하고, 세 번째 PI 층과 Ni/SnAg 범프 층을 올립니다. 경로는 38단계이며 노광기(EXP)와 현상기(DEV)를 6번, descum을 3번 다시 지나갑니다(re-entrant).

설비군은 13개, 설비는 모두 17대입니다. 시간은 lot 하나(배치 설비는 한 번 돌리는 데)의 평균이며, 모든 공정 시간은 감마분포(평균과 변동계수 cv)입니다.

| 설비군 | 내용 | 대수 | 배치 | MTBF / MTTR (h) | PM | 공정 시간(분, cv) |
|---|---|---|---|---|---|---|
| SPT | UBM, seed sputter | 2 | 1 | 60 / 4 | 타깃 교체 1500 kWh마다 480분, 웨이퍼당 0.2 kWh | UBM 75, seed 60 (0.05) |
| CTR | 후막 PR coat와 soft bake | 2 | 1 | 80 / 2 | 168시간마다 120분 | 60 (0.05) |
| EXP | 노광(stepper), PR과 PI | 2 | 1 | 100 / 3 | 336시간마다 240분 | PR 50, PI 40 (0.08) |
| DEV | 현상, PR과 PI | 2 | 1 | 120 / 1.5 | 168시간마다 60분 | PR 40, PI 35 (0.05) |
| DSC | descum(O2 plasma) | 1 | 1 | 40 / 2 | 168시간마다 180분 | 30 (0.05) |
| PLB | 범프 도금(Cu, Ni, SnAg cell) | 1 | 1 | 50 / 3 | 양극과 필터 교체 1500장마다 240분(예정보다 300장까지 일찍 해도 됨), 도금액 교체 15000장마다 720분 | Cu/Ni/SnAg 66, Ni/SnAg 54 (0.1) |
| PLR | RDL Cu 도금 | 1 | 1 | 50 / 3 | 양극과 필터 교체 2500장마다 240분(예정보다 500장까지 일찍 해도 됨) | 50 (0.1) |
| STR | PR strip(습식, 한 번에 2 lot) | 1 | 2 | 100 / 2 | 72시간마다 90분 | 45 (0.05) |
| ETC | UBM, seed 습식 식각 | 1 | 1 | 100 / 2 | 48시간마다 60분 | UBM 35, seed 30 (0.05) |
| PIC | PI coat | 1 | 1 | 80 / 2 | 168시간마다 120분 | 55 (0.05) |
| CUR | PI cure oven(한 번에 최대 4 lot) | 1 | 4 | 200 / 4 | 720시간마다 480분 | 300 (0.03) |
| RFL | reflow(컨베이어) | 1 | 1 | 150 / 2 | 336시간마다 120분 | 30 (0.05) |
| INS | 검사(AOI, 범프 높이) | 1 | 1 | 100 / 1 | 336시간마다 60분 | 45 (0.1) |

셋업은 노광기에만 둡니다. 앞 lot과 제품이나 층이 다르면 레티클 교체 15분이 들고, 방문의 절반에서 일어난다고 가정합니다.

q-time 구간은 다섯 개입니다. 모두 앞 공정이 끝난 뒤 다음 공정이 시작할 때까지의 시간입니다.

| 구간 | 앞 공정 → 다음 공정 | 최대 대기 | 넘으면 | WIP 상한 |
|---|---|---|---|---|
| Q1 | UBM 또는 seed sputter → PR coat (seed 산화) | 24시간 | 재작업: 산화막을 벗기고 다시 sputter | 없음 |
| Q2 | descum → 범프 도금 | 8시간 | 재작업: 다시 descum(출처 US 8,609,526) | 6 lot |
| Q3 | descum → RDL Cu 도금 | 8시간 | 재작업: 다시 descum(출처 같음) | 7 lot |
| Q4 | PI develop → cure | 8시간 | 재작업: PI를 벗기고 다시 coat | 없음 |
| Q5 | UBM etch → reflow (solder 표면 산화) | 24시간 | 폐기(scrap) | 없음 |

Q2와 Q3의 WIP 상한은 US 6,647,307의 식 (1) SW = λ(a2) × QT로 먼저 구했습니다. λ는 다음 공정 설비군의 공칭 처리 속도(대수 / 방문 가중 평균 공정 시간)입니다. 범프 도금은 lot당 평균 60분이므로 SW = 480 / 60 = 8 lot이고, RDL 도금은 50분이므로 9.6 lot입니다. 키트는 도금 정지에 대비한 여유로 2 lot을 빼서 6 lot과 7 lot을 씁니다. 2 lot의 여유는 가정입니다. 상한은 "구간에 이만큼 대기하면 descum에 더 넣지 않는다"는 뜻입니다.

## 검사 결과 (`check_kit.py`, 하루 18 lot)
가동률은 (공정 분 + 셋업 분 + PM 분) / (대수 × 1440분 × MTBF / (MTBF + MTTR))입니다. 배치는 늘 가득 찬다고 보고, q-time 초과로 생기는 재작업은 넣지 않았으므로 하한입니다.
- 병목은 범프 도금 PLB로 86.4 %입니다(공정 1080분, PM 94분).
- 다음은 노광 EXP 71.4 %, sputter SPT 67.5 %, 식각 ETC 62.1 %, cure CUR 58.5 %, 검사 INS 57.1 %, descum DSC 57.0 %, coat CTR 55.0 %, 현상 DEV 49.3 %, PI coat PIC 43.5 %, strip STR 42.3 %, reflow RFL 38.6 %, RDL 도금 PLR 27.8 %입니다.
- lot 하나는 평균 sputter 1.4번, 노광 2.0번, descum 1.4번, 범프 도금 1.0번, RDL 도금 0.4번 방문합니다.

## 가정 (모두 이 키트가 정한 값)
- 위 표의 모든 숫자: 설비 대수, 배치 크기, MTBF와 MTTR, PM 주기와 시간, 공정 시간과 cv, 셋업, 제품 비중, 투입 속도, lot 크기, q-time 길이, WIP 상한의 여유, q-time 초과의 결과(Q2와 Q3 제외).
- 고장과 수리 시간은 MTBF와 MTTR만 적었습니다. 분포는 각 예제가 정하며, 카드 25는 출처 논문처럼 지수분포로 둡니다.
- PM을 예정보다 일찍 해도 되는 구간(early window)은 범프 도금과 RDL 도금의 양극·필터 교체에만 있습니다. 일찍 해도 다음 예정 시점이 그대로인지는 키트가 정하지 않고 각 예제가 적습니다.
- 도금 PM 주기를 웨이퍼 수로 센 것은 US 6,471,845가 적은 관행(전하량 Ah 또는 처리한 웨이퍼 수)을 따른 것입니다. 웨이퍼당 Ah는 정하지 않았습니다.
- Q2의 8시간은 가정입니다. US 8,609,526은 descum 뒤 q-time이 "sometime shorter than 12 hours"라고만 적었고, 8시간이라는 값은 출처에 없습니다.
- 공정 흐름(seed 위에 mask를 만들고 descum한 뒤 도금)은 US 8,609,526의 배경 설명과 같은 순서입니다. 나머지 단계의 순서와 구성은 키트가 정했습니다.

## 키트가 나타내지 않는 것
- 실제 라인의 설비 대수, 공정 시간, 가동률, 수율, 고장 이력, PM 주기. 어느 회사의 라인과도 대조하지 않았습니다.
- 수율과 불량: 검사 판정 기준 미충족, 재작업 수율, q-time 외의 폐기는 없습니다.
- 설비 자격(어느 설비가 어느 제품을 처리할 수 있는지), 작업자, 반송(FOUP 이동)과 그 시간, 셋업의 순서 의존성, 도금액 농도와 보충, cell 단위의 도금 설비 구조.
- FOWLP, FOPLP, RDL interposer 공정. 웨이퍼 대 패널 비교는 없습니다.
- 수요와 납기. 키트는 투입 속도 하나만 정합니다.
- 2026-12-11에 다시 한 공개 자료 검토(arXiv와 Crossref 검색)에서도 범핑, RDL, FOWLP 라인의 공개 OR 모델이나 벤치마크는 찾지 못했습니다. 키트는 그 빈자리를 채우는 합성 무대이며, 공개 모델을 대신한다고 주장하지 않습니다.

## 예제에서 읽는 방법
예제 폴더(`examples/<NN>-<slug>/`)에서 키트는 `../../kits/bumping-line/line.json`입니다. `model.py`는 자기 위치를 기준으로 경로를 만들므로 `run.sh`를 어느 디렉터리에서 실행해도 같은 파일을 읽습니다(`run.sh`도 먼저 자기 폴더로 이동합니다).

```python
import sys
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parent.parent.parent / "kits" / "bumping-line"   # ../../kits/bumping-line
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT_DIR))
import check_kit

kit = check_kit.load(KIT_DIR / "line.json")
problems = check_kit.validate(kit)          # 비어 있지 않으면 예제를 멈춥니다
```

노트북에는 `__file__`이 없고, 커널의 작업 폴더가 노트북 폴더가 아닐 수 있습니다(`check_examples.py --notebooks`는 노트북을 임시 폴더에서 실행합니다). 그래서 노트북은 작업 폴더와 환경 변수 PWD에서 위로 올라가며 `kits/bumping-line/line.json`을 찾습니다(카드 25 노트북의 `kit_folder`, 카드 24 노트북과 같은 방식). 예제 폴더에서 열면 `../../kits/bumping-line`을 찾습니다. `check_kit.py`는 표준 라이브러리만 쓰므로 예제의 `requirements.txt`에 더할 것이 없습니다. 키트를 고치면 `python3 kits/bumping-line/check_kit.py`가 PASS를 출력하는지 먼저 보고, 키트를 쓰는 예제를 모두 다시 실행해 `output.txt`와 비교합니다(`check_examples.py --only <NN>`).

## 출처 (2026-12-11에 Google Patents 본문을 직접 열어 읽음)
특허 문서는 공개 문서이며 재사용 조건은 확인하지 않았습니다. 문장 인용과 링크만 씁니다.
- **US 8,609,526 B2**, "Preventing UBM oxidation in bump formation processes", 출원인 Taiwan Semiconductor Manufacturing Co., 공개 2013-12-17. https://patents.google.com/patent/US8609526B2/en
  - 문단 [0005]: "The UBM formation may include forming a copper seed layer and forming and patterning a mask on the copper seed layer so that a portion of the copper seed layer is exposed through an opening in the mask. A plating step is then performed to plate a thick copper layer on the exposed portion of the copper seed layer."
  - 문단 [0006]: "It was observed that the queue time (Q-time) after the descum step was often very short, sometime shorter than 12 hours, wherein the Q-time is the time that the respective wafer can be stored without incurring significant degradation before the copper plating is performed."
  - 문단 [0006]: "If the Q-time expires before the copper plating has been performed, the respective wafer has to be re-descumed to re-clean the surface of the wafer."
  - 문단 [0006]: "However, the re-descum would cause a change in the shape and dimension of the mask, and hence a change in the shape and dimension of the resulting plated copper."
  - 쓰는 곳: Q2와 Q3의 결과(다시 descum), 공정 순서. 숫자는 쓰지 않습니다. 이 특허의 해법(descum 뒤 환원 처리로 q-time을 48시간까지 늘림)은 키트에 넣지 않았습니다.
- **US 6,647,307 B1**, "Method for controlling queue time constraints in a fabrication facility", 출원인 Taiwan Semiconductor Manufacturing Co., 공개 2003-11-11. https://patents.google.com/patent/US6647307B1/en (이 렌더링에는 문단 번호가 없어 절 이름으로 적습니다.)
  - Background: "For example, wafers may need to be scrapped if the film quality is damaged by exposure to air."
  - Background: "Some lots may be forced to wait beyond the desired queue time due to insufficient capacity, for example when too many wafers are awaiting the same tool. To minimize this occurrence, a safety WIP (work in process) can be designed to control the dispatch problem within a queue time constraint."
  - Detailed Description: "In this approach, new wafers are not introduced to the relevant portion of the system if they will cause the WIP to exceed the safety WIP level." 바로 뒤의 식 (1)은 "SW(a1, a2) = λ(a2) × QT(a1, a2)"입니다.
  - Detailed Description: "However, the current safety WIP approach has at least three main problems."
  - 쓰는 곳: Q2와 Q3의 WIP 상한 규칙과 검사(`wip_cap_rule`). 전공정(fab) 특허이며 범핑에 한정된 내용은 아닙니다. Q5의 폐기는 이 특허의 일반적인 문장과 같은 종류이지만, reflow 앞 구간에 대한 근거는 아니므로 가정으로 둡니다.
- **US 6,471,845 B1**, "Method of controlling chemical bath composition in a manufacturing environment", 출원인 Novellus Systems와 International Business Machines, 공개 2002-10-29. https://patents.google.com/patent/US6471845B1/en
  - Detailed Description: "Conventional bath-replenishment systems are chiefly based on the amount of plating charge passed (e.g., in Ampere-hours) or on the number of workpieces processed."
  - 쓰는 곳: 도금 PM을 웨이퍼 수로 세는 근거(`count_basis_source`). 이 특허는 다마신 Cu 도금액에 관한 것이며, 범프 도금에 옮긴 것은 이 키트의 판단입니다.

## 열지 않은 자료
- 논문 한 편과 비용 모델 하나는 이번 키트 작업에서 다시 열지 않았습니다. 키트의 공정 흐름과 숫자는 이 자료에 근거하지 않습니다.
