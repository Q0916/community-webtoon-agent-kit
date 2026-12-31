# 사전 칸 분할로 전체 페이지 설계하기

한 페이지에서 발견과 반응을 어느 순서로 읽힐지 먼저 그려 보는 방식이다. [컷 시트](CUT_BASED_PRODUCTION.md)는 선택 후 분리해 간격을 잡지만, 여기서는 칸과 공백을 페이지 안에 함께 남긴다. 기존 전체 페이지의 작화 면적 비율은 가져오지 않는다.

![사전 칸 분할 가이드와 실제 생성 결과 비교](assets/predivided_layout_example.png)

6페이지에서 왼쪽 여백은 말풍선 세 개를 받고, 아래 칸의 열린 모서리는 ‘팟!’이 칸 밖으로 튀어나올 자리를 만든다.

## 말할 곳과 멈출 곳

- 긴 설명 칸은 좌우 여백을 비대칭으로 두어 한쪽에 말풍선을 받는다. 짧은 반응 칸을 한 박자 내려 엇갈리게 놓으면 읽는 순서가 또렷해진다.
- 시선을 한쪽으로 밀 때는 사선 천장, 인물이 경계를 넘을 때는 열린 모서리, 두 시선이 바로 부딪칠 때는 대각선 2분할을 써 본다.
- 멈칫하는 눈만 보이는 `135px` 극세 눈매 띠 아래에 `150-220px`의 공백을 두면 다음 반응이 늦게 드러난다. 이런 ‘공백 절벽’의 길이는 폰에서 읽어 보고 정한다. 똑같은 사각칸을 반복할 때도 무표정이 이어지는 농담처럼 같은 박자가 필요한지 살핀다.

## 페이지 파일 만들기

Python 3.10+에서 `python -m pip install Pillow`로 준비한다. [layout_primitives.py](../harness/scripts/layout_primitives.py)는 불러 쓰는 모듈이다. 저장소 루트에서 아래 Python 예시를 실행한다. 좌표는 최종 크기 기준이다.

```python
from pathlib import Path
from PIL import ImageDraw
from harness.scripts.layout_primitives import (
    new_canvas, draw_closed_polygon, draw_open_upper_right_rect,
    save_canvas, make_preview_grid,
)

canvas = new_canvas()
draw = ImageDraw.Draw(canvas)
draw_closed_polygon(draw, [(315, 90), (925, 90), (925, 695), (340, 695)])
draw_open_upper_right_rect(draw, 100, 860, 665, 1435, gap_x=125, gap_y=120)
page = save_canvas(canvas, Path("work/layouts/v1/P06.png"))
make_preview_grid([page], page.parent)
```

2배 크기로 그린 뒤 LANCZOS로 축소하는 2x 슈퍼샘플링을 쓴다. 결과는 `1024x1536` RGB PNG다. 바탕 `BG_WHITE=(255,255,255)`, 칸 안 `PANEL_FILL=(246,247,249)`, 테두리 `BORDER=(26,26,26)`, 선 두께 `BORDER_WIDTH=5px`로 구별한다. 문자·번호·라벨은 넣지 않는다. 여러 장이면 페이지를 모두 저장한 뒤 파일 목록으로 그리드를 한 번 만든다. 페이지와 그리드는 덮어쓸 수 없으므로 수정할 때는 원본을 남기고 `v2`처럼 새 경로를 쓴다.

## 확인하고 첨부하기

1. 사람과 에이전트가 `_preview_grid.png`로 읽는 순서, 크기 대비, 열린 선과 말풍선 자리를 확인한다. **그리드는 절대 `--ref`에 넣지 않는다.**
2. 칸 안내용으로는 해당 페이지 PNG 한 장만 첨부하고 [실제 입력](PROVIDER_ADAPTER.md)에 첨부 순서와 역할 `layout_guide`를 적는다. 캐릭터나 연속 장면 참조와 구별한다.
3. 가이드에 담기지 않는 정확한 대사와 화자, 행동의 이유, 비워 둘 곳과 넘쳐도 되는 경계를 본문으로 전한다. 예컨대 “위 칸의 상대가 ‘벌써 끝났어?’ 하고 묻는다. 두 칸 사이를 비워 잠깐 뜸을 들인다. 아래 칸에서 대답 대신 트로피를 들어 올린다. 트로피 끝만 열린 오른쪽 위 모서리를 넘어온다.”
4. 생성본을 직접 열어 공백이 남았는지, 소품이 답보다 먼저 보이지 않는지, 화자와 대사가 맞는지 확인한다. 가이드 파일 검사만으로 완성 화면의 배치를 알 수는 없다.
