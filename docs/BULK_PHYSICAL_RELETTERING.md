# 흰 말풍선 대사 일괄 물리 재식자

Director가 고른 원본에서 닫힌 흰 말풍선의 대사를 승인 대본으로 일괄 교체한다. 육안으로 놓친 한글 오류까지 고치기 위해 대상 대사를 모두 벡터 폰트로 다시 그린다. 4배 슈퍼샘플링 후 축소해 RGB PNG로 저장한다. 기존 글자를 유지하기로 한 곳은 제외한다.

SFX·UI·간판·그림·말풍선 외곽선은 보존한다. 열린 풍선, 유색·질감 배경, 선과 글자가 붙은 곳은 따로 검토한다. 그래픽·SFX·그림 자체의 보수가 요청된 경우에만 [이미지 모델 후수정 양식](../harness/templates/post_selection_page_finish_request.md)을 쓴다.

![흰 말풍선 일괄 물리 재식자 전후 및 안전 마스크 비교](assets/bulk_reletter_example.png)

9페이지에서 ‘그레이구난’을 ‘그레이구는’으로 고쳤다. 아래의 연한 청록색은 안전 영역, 진한 청록색은 작업 영역이며 ‘찌릿—’과 로봇 화면의 ‘???’는 원본 그대로다.

## 준비와 실행

Python 3.10+와 FreeType을 지원하는 Pillow, NumPy, SciPy, fontTools가 필요하다. [bulk_reletter.py](../harness/scripts/bulk_reletter.py)는 사용자가 지정한 글꼴 파일과 말풍선 좌표로 동작한다. 저장소 루트에서 실행한다.

```bash
python -m pip install Pillow numpy scipy fontTools
python -X utf8 harness/scripts/bulk_reletter.py --input-dir work/selected --balloons-json work/balloons.json --out-dir work/finish-v1/pages --manifest-out work/finish-v1/reletter_manifest.json --font work/fonts/NotoSansKR-VF.ttf --weight 800
```

선택 원본은 단일 프레임 RGB PNG로 준비한다. 입력 폴더 바깥에 새 결과 경로를 지정한다. 결과는 `pages/`에 원본과 같은 이름으로, 점검용 이미지는 매니페스트 옆 `masks/`에 저장된다. 수정할 때는 선택 원본에서 다시 시작해 `finish-v2`처럼 새 경로에 저장한다. 폰트와 작업 파일은 공개 저장소에 포함되지 않는다.

## balloons.json 작성하기

UTF-8 JSON 예시의 0을 원본 파일의 실제 SHA-256 소문자 16진수로 교체한다. 좌표와 대사도 선택 원본에 맞춘다.

```json
{
  "erosion_px": 6,
  "ink": "#111111",
  "pages": [{
    "file": "P01.png",
    "source_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
    "protected": [[570, 120, 840, 320]],
    "bubbles": [{
      "id": "01.1",
      "roi": [190, 540, 540, 702],
      "text": "벌써 끝났어?",
      "lines": ["벌써", "끝났어?"]
    }]
  }]
}
```

| 위치 | 필드 | 입력 방법 |
|---|---|---|
| 전역 | `font`, `weight` | 예시는 Noto Sans KR VF 굵기 800이다. CLI 값이 우선하며 JSON의 상대 폰트 경로는 JSON 폴더 기준이다. 다른 가변 폰트는 `wght` 범위 안에서, 정적 폰트는 실제 굵기와 같은 값으로 지정한다. 모든 문자의 글리프가 필요하다. |
| 전역 | `erosion_px`, `ink` | 기본 침식 거리 6px, 잉크 `#111111`. 양의 정수와 RGB 각 채널이 190 미만인 어두운 색을 쓴다. |
| `pages[]` | `file`, `source_sha256`, `protected` | 경로 없는 고유 파일명과 원본 해시가 필수다. 보호할 UI·효과음 등은 사각형 목록에 넣는다. |
| `bubbles[]` | `id`, `roi` | 페이지 내 고유 ID와 기존 대사 전체에 작은 여유만 더한 사각형이다. 모든 좌표는 원본 픽셀의 `[왼쪽, 위, 오른쪽, 아래]`이며 오른쪽·아래 끝은 제외한다. |
| `bubbles[]` | `text`, `lines` | 승인 문구와 실제 줄 배열이다. 기존 행 수를 유지하고 일반 공백을 제외한 문자를 일치시킨다. |
| 풍선별 선택값 | `dx`, `dy`, `pitch`, `size` | 중심 이동량, 줄 중심 간격, 시작 글자 크기다. 모두 px 단위다. |
| 풍선별 선택값 | `tracking_em`, `width_ratio`, `pad` | 자간(em), 기존 글자 폭 대비 허용 배율, 새 획의 최소 여백(px)이다. 기본값은 각각 `-0.024`, `1.04`, `13`이다. |

## 무엇을 확인하는가

1. `roi` 안에 완전히 들어온 어두운 조각을 글자로 간주한다. 작은 그림도 지워질 수 있으므로 보호 영역과 대조한다. 기존 획을 임시로 메운 뒤 연결된 내부를 flood-fill하고 가장자리를 침식해 안전 마스크를 만든다.
2. 안전 범위에서 기존 획 주변만 지우고 새 획을 찍는다. 작업 마스크는 지운 곳과 새 획의 합집합이다. 편집끼리 겹치거나 보호 영역에 닿으면 중단한다.
3. 저장된 PNG를 다시 열어 안전 마스크 밖(`outside_mask_changed_px`), 작업 마스크 밖(`outside_work_changed_px`), 보호 영역 안(`protected_changed_px`)의 변경을 각각 0px로 검증한다.
4. 매니페스트에서 원본·폰트·결과 해시, 여백과 잔획을 확인한다. `safe`·`work` 마스크와 지운 상태인 `blank`를 대조하고 원본 크기에서 대사·화자·띄어쓰기·행간·선 손상을 직접 읽는다. 픽셀 검사는 대본이나 좌표 입력의 정확성까지 판정하지 않는다. 새 페이지 PNG는 별도 폴더로 전달하고 Director가 채택한 파일로 조립한다.

2026-12-31 제작 사례에서 15페이지의 대사 82/82개가 대본과 일치했다. 최소 여백은 13px였고 SFX·UI 포함 보호 영역 33곳과 안전·작업 마스크 밖 변경은 각각 0px였다. 해당 원본과 설정에서 확인한 결과다.
