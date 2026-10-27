#!/usr/bin/env bash
# e111-workflow / check.sh — 읽기 전용 점검
# 현재 브랜치 이름, <base>..HEAD 커밋 메시지, Claude attribution 줄, (선택) MR 제목·본문을 검사한다.
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=_lib.sh
source "$HERE/_lib.sh"

usage() {
  cat <<'EOF'
사용법: check.sh [--base <ref>] [--title '<MR 제목>'] [--body <MR 본문 파일>]

  읽기 전용. 아무것도 바꾸지 않는다.
  - 현재 브랜치 이름이 컨벤션 문서 '브랜치' 형식인지
  - <base>..HEAD 커밋 제목이 컨벤션 문서 '커밋' 형식인지 (기본 base = origin/develop)
  - 커밋 본문에 Co-Authored-By: Claude / Generated with Claude Code 줄이 없는지
  - --title, --body를 주면 MR 제목·본문 (attribution 줄, Linear ID, Jira 링크)
  종료 코드: [실패]가 하나라도 있으면 1, 아니면 0
EOF
}

base=$E111_BASE_REF
title=""
body=""
while (($#)); do
  case $1 in
    --base) base=${2:?--base 값이 없다}; shift 2 ;;
    --title) title=${2?}; shift 2 ;;
    --body) body=${2:?--body 값이 없다}; shift 2 ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; die "알 수 없는 인자: $1" ;;
  esac
done

e111_require_repo

head1 "컨벤션 문서"
if e111_find_conv; then
  pass "읽음: $E111_CONV_SRC / $E111_CONV_REL"
  e111_conv_freshness
else
  info "컨벤션 문서는 저장소에 없다 (2026-10-27 뺐다). 라벨 목록은 스크립트 기본값을 쓴다"
fi
e111_load_labels
info "담당: ${E111_OWNERS[*]} / 분야: ${E111_KINDS[*]} (출처: $E111_LABEL_SRC)"

head1 "브랜치"
branch=$(git symbolic-ref --quiet --short HEAD || true)
BR_KEY="" BR_CLASS=""
if [[ -z $branch ]]; then
  fail "HEAD가 브랜치가 아니다 (detached)"
elif [[ $branch =~ $E111_PROTECTED_RE ]]; then
  fail "보호 브랜치 '$branch'에 있다. 스토리 브랜치에서 작업한다 (start-story.sh)"
elif e111_parse_branch "$branch"; then
  pass "$branch"
  info "분류 $BR_CLASS · 이슈 $BR_KEY · 설명 $BR_SLUG"
else
  fail "형식이 아니다: $branch"
  info "기대 형식: {담당}-{분야}/$E111_JIRA_PREFIX-N-영문-kebab-case (컨벤션 문서 '브랜치' 절)"
fi

sev=pass
bump() {
  case $1 in
    fail) sev=fail ;;
    warn) if [[ $sev != fail ]]; then sev=warn; fi ;;
  esac
}

head1 "커밋 ($base..HEAD)"
if ! git rev-parse -q --verify "$base^{commit}" >/dev/null; then
  fail "$base 를 찾을 수 없다 → git fetch origin $E111_BASE_BRANCH"
else
  if git merge-base --is-ancestor "$base" HEAD; then
    pass "HEAD가 $base 위에 있다"
  else
    warn "HEAD에 최신 $base 가 들어 있지 않다 → 필요하면 $base 위로 rebase"
  fi
  n_merge=$(git rev-list --count --merges "$base..HEAD")
  if ((n_merge > 0)); then
    warn "머지 커밋 ${n_merge}개 (squash 병합이라 MR에서는 합쳐진다)"
  fi
  mapfile -t shas < <(git rev-list --reverse --no-merges "$base..HEAD")
  if ((${#shas[@]} == 0)); then
    warn "$base 이후 커밋이 없다"
  fi
  for sha in "${shas[@]}"; do
    short=$(git rev-parse --short "$sha")
    subj=$(git log -1 --format=%s "$sha")
    msg=$(git log -1 --format=%B "$sha")
    sev=pass
    problems=()
    if [[ $subj =~ $E111_COMMIT_RE ]]; then
      c_class="${BASH_REMATCH[1]}-${BASH_REMATCH[2]}"
      c_key=${BASH_REMATCH[3]}
      if [[ -n $BR_KEY && $c_key != "$BR_KEY" ]]; then
        problems+=("이슈 키 $c_key ≠ 브랜치 $BR_KEY (다른 스토리 커밋이 섞였거나 쌓은 브랜치)")
        bump warn
      fi
      if [[ -n $BR_CLASS && $c_class != "$BR_CLASS" ]]; then
        problems+=("분류 $c_class ≠ 브랜치 $BR_CLASS")
        bump warn
      fi
    else
      problems+=("제목 형식이 아니다. 기대: [{분류}] {요약} ($E111_JIRA_PREFIX-N)")
      bump fail
    fi
    att=$(grep -iE "$E111_ATTRIB_RE" <<<"$msg" | head -n1 || true)
    if [[ -n $att ]]; then
      problems+=("금지된 attribution 줄: $att")
      bump fail
    fi
    if grep -qE "$E111_LINEAR_RE" <<<"$msg"; then
      problems+=("Linear ID(SSA-N)가 있다. Jira와 Linear는 연결하지 않는다")
      bump warn
    fi
    "$sev" "$short $subj"
    for p in "${problems[@]}"; do info "- $p"; done
  done
fi

if [[ -n $title ]]; then
  head1 "MR 제목"
  t=${title#Draft: }
  if [[ $t =~ $E111_COMMIT_RE ]]; then
    pass "$title"
    t_class="${BASH_REMATCH[1]}-${BASH_REMATCH[2]}"
    t_key=${BASH_REMATCH[3]}
    if [[ -n $BR_KEY && $t_key != "$BR_KEY" ]]; then warn "제목의 이슈 키 $t_key ≠ 브랜치 $BR_KEY"; fi
    if [[ -n $BR_CLASS && $t_class != "$BR_CLASS" ]]; then warn "제목의 분류 $t_class ≠ 브랜치 $BR_CLASS"; fi
  else
    fail "형식이 아니다: $title"
    info "기대: [{분류}] {제목} ($E111_JIRA_PREFIX-N) (컨벤션 문서 'Merge Request' 절)"
  fi
  if grep -qE "$E111_LINEAR_RE" <<<"$title"; then fail "제목에 Linear ID(SSA-N)가 있다"; fi
  if grep -qiE "$E111_ATTRIB_RE" <<<"$title"; then fail "제목에 Claude attribution 문구가 있다"; fi
fi

if [[ -n $body ]]; then
  head1 "MR 본문 ($body)"
  if [[ ! -r $body ]]; then
    fail "본문 파일을 읽을 수 없다"
  else
    att=$(grep -niE "$E111_ATTRIB_RE" "$body" | head -n1 || true)
    if [[ -n $att ]]; then fail "금지된 attribution 줄: $att"; else pass "Claude attribution 줄 없음"; fi
    lin=$(grep -nE "$E111_LINEAR_RE" "$body" | head -n1 || true)
    if [[ -n $lin ]]; then fail "Linear ID(SSA-N)가 있다: $lin"; else pass "Linear ID 없음"; fi
    if grep -qE "https://$E111_JIRA_SITE/browse/$E111_JIRA_PREFIX-[0-9]+" "$body"; then
      pass "Jira 이슈 링크 있음"
      if [[ -n $BR_KEY ]] && ! grep -qE "browse/$BR_KEY([^0-9]|\$)" "$body"; then
        warn "본문의 Jira 링크가 브랜치 이슈 $BR_KEY 가 아니다"
      fi
    else
      fail "Jira 이슈 링크(https://$E111_JIRA_SITE/browse/$E111_JIRA_PREFIX-N)가 없다"
    fi
    n_empty=$(grep -cE '^[[:space:]]*-[[:space:]]*(\[ \])?[[:space:]]*$' "$body" || true)
    if ((n_empty > 0)); then warn "비어 있는 항목 ${n_empty}개 (템플릿의 '-', '- [ ]' 자리를 채우거나 지운다)"; fi
    n_ph=$(grep -cE "(browse/$E111_JIRA_PREFIX-|: F-)[[:space:]]*\$" "$body" || true)
    if ((n_ph > 0)); then warn "채우지 않은 자리표시자 ${n_ph}개 (예: '관련 요구사항: F-')"; fi
  fi
fi

head1 "결과"
printf '통과 %d · 주의 %d · 실패 %d\n' "$E111_N_PASS" "$E111_N_WARN" "$E111_N_FAIL"
if ((E111_N_FAIL > 0)); then exit 1; fi
