# Post-Selection Page Finish Request

Use this optional image-model pass only for requested graphics, SFX or artwork repairs after the Director selects a page with approved composition, acting, cast and story beat. For dialogue alone, use [bulk relettering](../../docs/BULK_PHYSICAL_RELETTERING.md).
흰 말풍선 대사만 고칠 때는 [일괄 물리 벡터 재식자](../../docs/BULK_PHYSICAL_RELETTERING.md)를 기본으로 한다. 이 양식은 구도·핵심 연기·인물·이야기 흐름이 맞는 선택본에서 그래픽·SFX·그림 보수를 요청받은 경우에만 사용한다. 기존 글자 유지 결정을 지킨다.

## Source

- page/cut ID:
- selected source path:
- selected source SHA-256:
- why this candidate was selected:

Do not overwrite the selected source. Produce a new candidate.
(선택된 성공 원본 파일은 덮어쓰지 않고 보존하며, 수정본은 새 후보 경로로 생성한다.)

## Text Within the Approved Repair

List only text affected by the approved graphic repair. Preserve all other lettering. Omit this section when no lettering changes are authorized. Keep placement metadata off the page.
승인된 그래픽 보수에 포함된 글자만 표에 적는다. 그 밖의 글자는 그대로 두고 위치 안내용 메타데이터는 그리지 않는다.

| read_order | cut | text_owner | owner_role | attachment_hint | text_class | exact Korean text |
|---:|---|---|---|---|---|---|
| 1 |  |  |  |  |  |  |

Preserve exact Korean spelling, spacing, punctuation, ownership, and reading order. Add no labels, quotes, subtitles, or explanatory text.
(맞춤법, 띄어쓰기, 문장부호, 발화자 귀속, 읽는 순서를 정확히 지키며 설명 라벨이나 임의의 부제를 덧붙이지 않는다. 스마트폰 축소 표시에서도 읽히도록 글자 대비와 말풍선 안 여백을 확보한다.)

## Visual Repairs

Use natural descriptions of the intended result. Do not redesign the page.
(전체 구도를 새로 갈아엎지 말고, 실제로 화면에 보여야 할 자연스러운 결과 상태를 묘사한다.)

1. cut / subject / current failure / desired natural result:

## Keep

- page geometry and whitespace rhythm;
- named-character identity and accepted acting;
- unlisted props, backgrounds, effects, and composition;
- full canvas, dimensions, and edges.

## Output And Review

- output path/branch ID:
- reviewer: User/Director
- on failure, branch from the selected original or last accepted output, never from a degraded rejected edit.
- regenerate instead when structure, causal beat, core acting, identity, source/fact boundary, or most of the page is wrong.
