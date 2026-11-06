#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# evidence.sh — 저장소에서 자산화 근거를 모은다. 읽기 전용이다.
# 사용:
#   evidence.sh                                   저자 표기 목록만 (어느 것이 본인인지 사용자에게 묻는다)
#   evidence.sh --author '<정규식>' [--ref origin/develop] [--since YYYY-MM-DD] [--gl-user <GitLab 사용자명>]
# 출력: 본인 커밋(merge 제외), 본인 머지 커밋, 건드린 파일 횟수, 파일별 최초 생성 커밋, GitLab MR(작성·리뷰)
set -euo pipefail

AUTHOR=""; REF=""; SINCE=""; GLUSER=""
while [ $# -gt 0 ]; do
  case "$1" in
    --author) AUTHOR="$2"; shift 2 ;;
    --ref) REF="$2"; shift 2 ;;
    --since) SINCE="$2"; shift 2 ;;
    --gl-user) GLUSER="$2"; shift 2 ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    *) echo "모르는 옵션: $1" >&2; exit 2 ;;
  esac
done

ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "git 저장소 안에서 실행한다" >&2; exit 1; }
cd "$ROOT"

if [ -z "$REF" ]; then
  if git rev-parse -q --verify origin/develop >/dev/null 2>&1; then REF=origin/develop
  elif git rev-parse -q --verify origin/main >/dev/null 2>&1; then REF=origin/main
  else REF=HEAD; fi
fi

echo "---- 저장소: $ROOT"
echo "---- 기준 ref: $REF  (최신 $(git log -1 --format='%h %ad' --date=short "$REF"))"
echo
echo "---- 저자 표기 (커밋 수, 같은 사람이 여러 표기로 나올 수 있다)"
git shortlog -sne "$REF"
echo

if [ -z "$AUTHOR" ]; then
  echo "어느 표기가 본인인지 사용자에게 묻고, --author '<정규식>' 으로 다시 실행한다. 예: --author 'Sanghae|김상해'"
  exit 0
fi

SINCE_OPT=()
if [ -n "$SINCE" ]; then SINCE_OPT=(--since="$SINCE"); fi

echo "---- 본인 커밋 (merge 제외): --author='$AUTHOR'"
git -c core.quotePath=false log "$REF" --no-merges --perl-regexp --author="$AUTHOR" "${SINCE_OPT[@]}" --format='%h %ad %an | %s' --date=short
echo
echo "---- 본인 머지 커밋 (머지한 사람이지 코드 작성자가 아니다)"
git -c core.quotePath=false log "$REF" --merges --perl-regexp --author="$AUTHOR" "${SINCE_OPT[@]}" --format='%h %ad %an | %s' --date=short
echo
echo "---- 본인 커밋이 건드린 파일 (횟수 내림차순)"
git -c core.quotePath=false log "$REF" --no-merges --perl-regexp --author="$AUTHOR" "${SINCE_OPT[@]}" --name-only --format='' \
  | grep -v '^$' | sort | uniq -c | sort -rn
echo
echo "---- 파일별 최초 생성 커밋 (만든 것 / 고친 것 구분용). 본인이 건드린 파일만"
git -c core.quotePath=false log "$REF" --no-merges --perl-regexp --author="$AUTHOR" "${SINCE_OPT[@]}" --name-only --format='' \
  | grep -v '^$' | sort -u | while IFS= read -r f; do
    first=$(git -c core.quotePath=false log "$REF" --diff-filter=A --format='%h %ad %an' --date=short -- "$f" | tail -1)
    printf '%s  <-  %s\n' "$f" "${first:-?}"
  done
echo

URL=$(git remote get-url origin 2>/dev/null || true)
if [ -n "$GLUSER" ] && command -v glab >/dev/null 2>&1; then
  case "$URL" in
    *gitlab*|*lab.ssafy.com*)
      HOST=$(printf '%s' "$URL" | sed -E 's#^(git@|https?://)([^/:]+)[:/].*#\2#')
      PROJ=$(printf '%s' "$URL" | sed -E 's#^(git@|https?://)[^/:]+[:/]##; s#\.git$##')
      ENC=$(python3 -c 'import sys,urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$PROJ")
      TMP=$(mktemp)
      for role in author_username reviewer_username; do
        echo "---- GitLab MR ($role=$GLUSER, state=all)"
        if glab api --hostname "$HOST" "projects/$ENC/merge_requests?$role=$GLUSER&state=all&per_page=100" > "$TMP" 2>/dev/null; then
          python3 - "$TMP" <<'EOF'
import json, sys
for m in json.load(open(sys.argv[1], encoding='utf-8')):
    when = (m.get('merged_at') or m.get('created_at') or '')[:10]
    print(f"!{m['iid']:<4} {m['state']:<7} {when} {m['author']['username']:<14} {m['title']}")
EOF
        else
          echo "(glab 호출 실패. --hostname $HOST 로그인 여부를 본다)"
        fi
        echo
      done
      rm -f "$TMP"
      ;;
  esac
fi

if command -v gh >/dev/null 2>&1; then
  case "$URL" in
    *github.com*)
      echo "---- GitHub PR (author=@me, state=all)"
      gh pr list --author @me --state all --limit 100 --json number,state,mergedAt,title \
        --template '{{range .}}#{{.number}} {{.state}} {{.mergedAt}} {{.title}}{{"\n"}}{{end}}' || true
      ;;
  esac
fi
