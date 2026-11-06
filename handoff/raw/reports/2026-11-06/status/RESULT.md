> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# E111 현황 보고서 PDF 결과 (2026-11-06)

지시: `evidence/2026-11-06-status-report/DIRECTIVE.md`

## 결론

PDF 를 만들었다. A4 6쪽, 기준 시각 2026-11-06 16:48 KST, 기준 커밋 develop `66fe017`. 커밋, push, MR, MR 댓글, 승인, merge, Jira 쓰기, Pi·EC2 접속은 하지 않았다. PDF 를 열지 않았다.

| 산출물 | 경로 |
|---|---|
| 소스 | `~/1557591/job/projects/S15P31E111/reports/2026-11-06/status/status.tex` |
| PDF | 같은 폴더 `E111_현황보고_1106.pdf` |
| PDF 사본 | `/mnt/c/Users/SSAFY/Downloads/E111_현황보고_1106.pdf` (sha256 앞 16자 `981804ee26d64a95`, 두 파일 같음) |

빌드: `tectonic --keep-logs status.tex`. 스크립트는 만들지 않았다. 로그와 쪽 그림은 임시 폴더에서 만들고 지웠다.

## 사실표와 달라서 본문에 지금 값을 쓴 것

| 사실표 (16:23) | 지금 값 | 근거 |
|---|---|---|
| 「오늘 merge 4건」 | 김상해 MR 이 4건이다. develop 의 오늘 merge 는 7건이다 (`d8e1fb5`, `6cc7930`, `5e3e6cd` 추가) | `git log --first-parent` |
| -187 언급 없음 | In Progress, 담당 이정범. 16:32 읽기에서는 To Do 였고 16:48 읽기에서 바뀌었다 | Jira |
| -66 To Do | To Do, 담당 김상해 | Jira |
| !89 CI 2건 위치 (리뷰는 `:178`, `:182`) | `.gitlab-ci.yml:181`, `:185`. 내용은 그대로 남아 있다 | `git grep` |

## 사실표에 없어서 더한 것

- **!86 은 리뷰어와 승인자가 작성자 김상해다.** -167 AC 는 이정범 지정이다. 본문 4절과 표 7에 적었다. !87, !88, !89 의 승인자는 이정범이다.
- 이정범이 !86, !89 에 댓글을 1건씩 남겼다. 독립 리뷰 댓글은 어느 MR 에도 없다 (사실표와 같다).
- CI `test-backend` (잡 860484, `66fe017`): 1294 passed, 17 skipped. skip 사유는 잡 출력에 없다.
- `dd00a05` 와 `66fe017`, `0a23c53` 과 `0b78394` 는 `git diff` 출력이 없다. 그래서 1284 는 지금 develop 의 값으로 쓸 수 있다.
- 파이프라인 274712, 274863 은 다음 merge 직후 canceled 다. 자동 취소는 시각으로 한 추정이다.
- !88 도구는 !86·!87 의 새 동작 넷을 판정하지 않는다 (`RESULT-rebase.md` 확인하지 않은 것).
- !91 은 권준선 리뷰 뒤 이승현이 고침 커밋 `94d5842` 를 올렸다. 승인은 0이다. 실행으로 확인하지 않았다.
- `-169` AC 일부를 !92 가 맡았다. 물리 버튼은 !92 범위 밖이다. -169 범위 축소는 의견으로 적었다.
- 끝나는 조건 네 줄은 원문에 표로 있는 것이 아니다. 보안 보고서의 시연 전 항목과 미측정 목록에서 뽑았고 (의견) 으로 표시했다.

## 확인한 명령과 결과

| 명령 | 결과 |
|---|---|
| `git fetch origin develop`, `git log --first-parent origin/develop` | `66fe017`. 16:31, 16:48, 16:49 세 번 같다 |
| `glab api --hostname lab.ssafy.com ".../merge_requests?state=opened"` | !92, !91 두 건. 16:49 도 같다 |
| 같은 API `.../merge_requests/{86..89,91,92}`, `/approvals`, `/notes` | !86~!89 merged, merge SHA 와 시각이 사실표와 같다. !91, !92 승인 0 |
| 같은 API `.../pipelines?ref=develop`, `/pipelines/275054/jobs`, `/jobs/860484/trace` | 275054 success, 잡 5개 모두 success |
| `twg jira workitem get S15P31E111-<키> --site ssafy.atlassian.net` (167, 168, 156, 181, 169, 170, 185, 187, 66) | 위 표 말고 사실표와 같다. -169, -170 담당 미지정 |
| `git rev-list --left-right --count origin/develop...HEAD`, `git status --porcelain` (-183, -184, -62, -65, -67) | 뒤 10. 앞 13, 2, 1, 3, 2. 더러운 파일 0 |
| `git ls-remote --heads origin <다섯 브랜치>` | 0건 |
| `git merge-tree --write-tree --name-only origin/develop <브랜치>` (객체는 임시 폴더) | -62, -65, -67 충돌 없음. -184 `floor.py`, `floor_link.py`. -183 `device_b.py`, `screen_ws.py`, `test_device_b.py`, `test_device_b_end_to_end.py` |
| `git grep` (origin/develop) | `judge.py:60`, `events.py:633`, `node.py:399`, `floor_link.py:299`, `.gitlab-ci.yml:181,185`, `strings.ts:63`, `device_link.py:24`, `backend/device` 의 `ButtonPress` 0건 |
| 보안 보고서 표 계산 | 오프라인 CRITICAL 1, HIGH 4, MEDIUM 7, LOW 9. EC2 HIGH 2, MEDIUM 2, LOW 4 |
| `tectonic --keep-logs status.tex` | Overfull 0, Missing character 0 |
| `pdfinfo.exe`, `pdffonts.exe` | 6쪽, A4. 글꼴 모두 임베드 |
| `pdftoppm.exe -r 105 -png`, 쪽 그림을 직접 봄 | 표 넘침, 글자 잘림, 깨진 글자, 빈 쪽 없음 |
| `pdftotext.exe` 뒤 금지어 검색 | 도구 이름, 금지 표현, 비밀 관련 낱말, 옛 요구사항 ID 0건. 「AI 도구」 1회 |
| `git status --short` (이 워크트리) | 0줄 |

**`pdftoppm` 이 WSL PATH 에 없었다.** Windows 에 설치된 poppler 25.07.0 의 `pdftoppm.exe` 를 전체 경로로 불렀다. 경로는 `wslpath -w` 로 바꿨다. 새로 설치한 것은 없다.

## 고친 것

1. 그림 1의 `WebSocket` 라벨이 점선 틀 위로 나갔다. 라벨을 선 위아래로 나누고 칸 간격을 넓혔다.
2. 표 4, 6, 7의 좁은 칸이 양쪽 정렬로 벌어졌다. 왼쪽 정렬 칸으로 바꿨다.
3. 표 7 `.gitlab-ci.yml` 칸의 2.6 pt 넘침을 줄을 나눠 고쳤다.
4. 6쪽이 참고 자료 5줄만 남는 거의 빈 쪽이었다. 원문에 있는 내용으로 채웠다: 시나리오별 판정 수(표 3), 수집 항목과 한계, 시연 전 조치, 끝나는 조건.
5. 「끝나는 조건」 소제목이 5쪽 끝에 혼자 남았다. 목록과 묶었다.
6. mono 글꼴에서 벌어져 보이던 「파일:줄」을 본문 글꼴 문장으로 바꿨다.
7. 수치의 조건을 맞췄다: 표 2 제목에 망 조건, !91 고침 커밋, -187 상태를 반영했다.

## 지시와 다르게 한 것

없다. 절 번호는 지시문 목록대로 1 초록부터 12 참고 자료까지 달았다. `turn.tex` 는 초록과 자료에 번호가 없어 이 점만 다르다.

## 확인하지 않은 것

- Pi, EC2, 공개 주소. 접속하지 않았다.
- 시험과 시나리오 재실행. 근거 문서 값이고, CI 잡 출력과 판정표 결과 줄만 직접 읽었다.
- 로컬 브랜치 다섯과 !91, !92 의 코드. !92 본문 수치는 이정범 측정 값 그대로이며 대조하지 않았다.
- !92 독립 리뷰. `evidence/2026-11-06-review/mr92.md` 가 16:49 에 없어서 「진행 중, 결과 파일 없음」으로 적었다. 나중에 나오면 6절이 낡는다.
- `-183 이 대부분 처리` 는 `node.py:302` 의 조건식과 -183 결과 문서로 봤다. `device_b.py` 쪽 줄은 결과 문서로만 봤다. EC2 원본 보존 기간은 그 범위 밖이라 본문에 나눠 적었다.
- 「백엔드 전체 정리」 문서 전체를 코드와 대조하는 일. 인용한 줄만 대조했다.
- 옛 요구사항·결정 ID. 저장소에 정본이 없어 본문에 쓰지 않았다.

DONE
