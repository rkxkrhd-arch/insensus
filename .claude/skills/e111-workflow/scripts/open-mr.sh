#!/usr/bin/env bash
# e111-workflow / open-mr.sh — 현재 스토리 브랜치 → develop MR
# 기본은 미리보기 (GitLab·Jira는 읽기만, 본문 초안 파일만 만든다). --apply를 주면 push와 MR 생성을 실행한다.
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=_lib.sh
source "$HERE/_lib.sh"

usage() {
  cat <<'EOF'
사용법: open-mr.sh [옵션] [--apply]

  현재 스토리 브랜치로 develop 대상 MR을 만드는 명령을 보여 준다.
  1) 미리보기로 본문 초안을 만든다 → 2) 초안 파일을 고친다 → 3) 같은 명령에 --apply

옵션:
  --title '<요약>'       제목의 요약 부분. [분류]와 (이슈키)는 브랜치에서 붙인다.
                         '['로 시작하면 전체 제목으로 쓴다. 기본: Jira 스토리 제목에서 [담당]을 뺀 것
  --body-file <파일>     MR 본문 파일. 기본: ${TMPDIR:-/tmp}/e111-mr/<브랜치>.md 초안
                         (없으면 .gitlab/merge_request_templates/Default.md 로 만든다)
  --regen                기본 초안을 템플릿에서 다시 만든다 (고친 내용은 사라진다)
  --milestone <M1|제목>  마일스톤. 기본: 오늘 날짜가 기간에 들어가는 활성 마일스톤
  --estimate <2h>        예상 시간. 기본: 템플릿의 /estimate 값
  --reviewer <username>  리뷰어 GitLab username. 여러 번 줄 수 있다 (reference/ids.md)
  --draft                Draft MR로 만든다
  --no-jira              Jira 조회 생략 (그러면 --title 필요)
  --apply                push + MR 생성 + 예상 시간 기록을 실행한다
EOF
}

title_arg="" body_file="" regen=0 ms_arg="" est_arg="" draft=0 use_jira=1
reviewers=()
while (($#)); do
  case $1 in
    --title) title_arg=${2?}; shift 2 ;;
    --body-file) body_file=${2:?--body-file 값이 없다}; shift 2 ;;
    --regen) regen=1; shift ;;
    --milestone) ms_arg=${2:?--milestone 값이 없다}; shift 2 ;;
    --estimate) est_arg=${2:?--estimate 값이 없다}; shift 2 ;;
    --reviewer) reviewers+=("${2:?--reviewer 값이 없다}"); shift 2 ;;
    --draft) draft=1; shift ;;
    --no-jira) use_jira=0; shift ;;
    --apply) APPLY=1; shift ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; die "알 수 없는 인자: $1" ;;
  esac
done

e111_require_repo
command -v glab >/dev/null 2>&1 || die "glab 이 없다"
e111_find_conv || true
e111_load_labels

branch=$(git symbolic-ref --quiet --short HEAD) || die "브랜치가 아니다 (detached HEAD)"
e111_parse_branch "$branch" || die "스토리 브랜치 형식이 아니다: $branch → check.sh 로 확인"
key=$BR_KEY
git rev-parse -q --verify "$E111_BASE_REF^{commit}" >/dev/null || die "$E111_BASE_REF 가 없다 → git fetch origin $E111_BASE_BRANCH"
(($(git rev-list --count "$E111_BASE_REF..HEAD") > 0)) || die "$E111_BASE_REF 이후 커밋이 없다"

e111_banner
printf '브랜치: %s → %s\n' "$branch" "$E111_BASE_BRANCH"
if [[ -n $(git status --porcelain) ]]; then warn "커밋하지 않은 변경이 있다 (MR에 들어가지 않는다)"; fi

# ---- 이미 열린 MR -------------------------------------------------------
head1 "이미 열린 MR"
existing=$(e111_gl "$E111_GL_API_PROJECT/merge_requests?state=opened&source_branch=$(e111_uri "$branch")" 2>/dev/null) ||
  die "GitLab API 조회 실패 → glab auth status --hostname $E111_GL_HOST"
if (($(jq 'length' <<<"$existing") > 0)); then
  jq -r '.[] | "       !\(.iid) \(.title)\n       \(.web_url)"' <<<"$existing"
  info "이 브랜치의 MR이 이미 열려 있다. 새로 만들지 않는다 (새 커밋은 git push 만 하면 MR에 붙는다)"
  e111_jira_hint "$key" "In Progress" "$E111_TR_PROGRESS"
  exit 0
fi
info "없음"

# ---- Jira -------------------------------------------------------------
j_status="" j_summary=""
if ((use_jira)); then
  head1 "Jira $key"
  if brief=$(e111_jira_brief "$key"); then
    IFS=$'\t' read -r j_status j_summary _ _ <<<"$brief"
    info "$j_status · $j_summary"
  else
    warn "Jira 조회 실패 (twg). 제목은 --title 로 준다"
  fi
fi

# ---- 제목 -------------------------------------------------------------
if [[ $title_arg == \[* ]]; then
  title=$title_arg
else
  summ=$title_arg
  if [[ -z $summ && -n $j_summary ]]; then
    summ=$(sed -E 's/^\[[a-z]+\][[:space:]]*//' <<<"$j_summary")
  fi
  if [[ -z $summ ]]; then
    first=$(git log --reverse --no-merges --format=%s "$E111_BASE_REF..HEAD" | grep -F "($key)" | head -n1 || true)
    summ=$(sed -E 's/^\[[^]]+\][[:space:]]*//; s/[[:space:]]*\([A-Z0-9]+-[0-9]+\)$//' <<<"$first")
  fi
  [[ -n $summ ]] || die "제목을 정할 수 없다 → --title '<요약>'"
  title="[$BR_CLASS] $summ ($key)"
fi
if ((draft)); then title="Draft: $title"; fi

# ---- MR 템플릿 찾기: 워크트리 → origin/develop → origin/main → 다른 원격 브랜치 ----
tpl_file="" tpl_src=""
if [[ -r $E111_TOP/$E111_MR_TPL_REL ]]; then
  tpl_file=$E111_TOP/$E111_MR_TPL_REL
  tpl_src='워크트리'
else
  while read -r ref; do
    [[ $ref == origin || $ref == origin/HEAD ]] && continue
    if git cat-file -e "$ref:$E111_MR_TPL_REL" 2>/dev/null; then
      tpl_file=$E111_TMP/mr-template.md
      git show "$ref:$E111_MR_TPL_REL" >"$tpl_file"
      tpl_src=$ref
      break
    fi
  done < <(printf '%s\n' origin/develop origin/main
    git for-each-ref --sort=-committerdate --format='%(refname:short)' refs/remotes/origin)
fi

# 본문 초안 만들기. 템플릿의 quick action 줄(/assign, /label ...)과 그 설명 주석은 뺀다:
# 라벨·마일스톤·담당자·리뷰어는 API 필드로, 예상 시간은 time_estimate API로 넣는다.
make_body() {
  local out=$1 work
  work=$(git log --reverse --no-merges --format=%s "$E111_BASE_REF..HEAD" | grep -F "($key)" || true)
  [[ -n $work ]] || work=$(git log --reverse --no-merges --format=%s "$E111_BASE_REF..HEAD")
  work=$(sed -E 's/^\[[^]]+\][[:space:]]*//; s/[[:space:]]*\([A-Z0-9]+-[0-9]+\)$//; s/^/- /' <<<"$work")
  if [[ -n $tpl_file ]]; then
    printf '%s\n' "$(E111_KEY=$key E111_PRE=$E111_JIRA_PREFIX E111_WORK=$work awk '
      BEGIN { key = ENVIRON["E111_KEY"]; pre = ENVIRON["E111_PRE"]; work = ENVIRON["E111_WORK"] }
      incom { buf = buf "\n" $0; if ($0 ~ /-->/) { incom = 0; if (buf !~ /quick action/) print buf; buf = "" } next }
      /^<!--/ && !/-->/ { incom = 1; buf = $0; next }
      /^\/[a-z_]+( |$)/ { next }
      /^## / { sec = $0; filled = 0 }
      { line = $0; if (line ~ ("browse/" pre "-$")) sub(pre "-$", key, line) }
      sec ~ /작업 내용/ && !filled && line ~ /^-[[:space:]]*$/ && work != "" { print work; filled = 1; next }
      { print line }
      END { if (incom) print buf }' "$tpl_file")" >"$out"
  else
    printf '관련 이슈: https://%s/browse/%s\n\n## 작업 내용\n\n%s\n\n## 완료 조건 (AC)\n\n- [ ] (Jira 스토리의 AC를 붙인다)\n' \
      "$E111_JIRA_SITE" "$key" "$work" >"$out"
  fi
}

head1 "본문"
draft_dir="${TMPDIR:-/tmp}/e111-mr"
stem=${branch//\//__}
if [[ -z $body_file ]]; then
  body_file=$draft_dir/$stem.md
  if [[ -f $body_file && $regen == 0 ]]; then
    info "기존 초안을 쓴다: $body_file (템플릿에서 다시 만들려면 --regen)"
  else
    mkdir -p "$draft_dir"
    make_body "$body_file"
    info "초안을 만들었다: $body_file"
  fi
  if [[ -n $tpl_file ]]; then
    info "템플릿: $tpl_src:$E111_MR_TPL_REL"
    case $tpl_src in
      '워크트리' | origin/develop | origin/main) ;;
      *) warn "템플릿이 아직 $E111_BASE_BRANCH 에 없어 $tpl_src 판을 썼다" ;;
    esac
  else
    warn "MR 템플릿을 찾지 못해 컨벤션 문서 'Merge Request' 절의 최소 형식으로 만들었다"
  fi
else
  [[ -r $body_file ]] || die "본문 파일이 없다: $body_file"
  info "본문 파일: $body_file"
fi

# ---- 라벨·마일스톤·담당자·리뷰어·예상 시간 -------------------------------
labels="$BR_OWNER,$BR_KIND"

ms_json=$(e111_gl "$E111_GL_API_PROJECT/milestones?state=active&per_page=100" 2>/dev/null) || ms_json='[]'
if [[ -n $ms_arg ]]; then
  ms=$(jq -c --arg m "$ms_arg" '[.[] | select(.title == $m or (.title | startswith($m + " ")))] | first // empty' <<<"$ms_json")
  [[ -n $ms ]] || die "마일스톤 '$ms_arg'을 찾지 못했다. 있는 것: $(jq -r '[.[].title] | join(", ")' <<<"$ms_json")"
else
  ms=$(jq -c --arg d "$(date +%F)" '
    ([.[] | select(.start_date != null and .due_date != null and .start_date <= $d and $d <= .due_date)] | first)
    // ([.[] | select(.start_date != null and .start_date > $d)] | sort_by(.start_date) | first)
    // empty' <<<"$ms_json")
fi
ms_id=$(jq -r '.id // empty' <<<"${ms:-null}")
ms_title=$(jq -r '.title // empty' <<<"${ms:-null}")

me_json=$(e111_gl user 2>/dev/null) || me_json='{}'
me_id=$(jq -r '.id // empty' <<<"$me_json")
me_name=$(jq -r '.username // empty' <<<"$me_json")

rev_ids=() rev_names=()
for r in "${reviewers[@]}"; do
  r=${r#@}
  if [[ $r =~ ^[0-9]+$ ]]; then
    rev_ids+=("$r"); rev_names+=("id $r"); continue
  fi
  u=$(e111_gl "users?username=$(e111_uri "$r")" 2>/dev/null | jq -r '.[0].id // empty' || true)
  [[ -n $u ]] || die "GitLab 사용자 '$r'을 찾지 못했다 (reference/ids.md)"
  rev_ids+=("$u"); rev_names+=("$r")
done

estimate=$est_arg
if [[ -z $estimate && -n $tpl_file ]]; then
  estimate=$(awk '/^\/estimate / { print $2; exit }' "$tpl_file")
fi

# ---- push 필요 여부 -----------------------------------------------------
if git show-ref --verify -q "refs/remotes/origin/$branch"; then
  if [[ $(git rev-parse "refs/remotes/origin/$branch") == "$(git rev-parse HEAD)" ]]; then
    push=none
  elif git merge-base --is-ancestor "refs/remotes/origin/$branch" HEAD; then
    push=ff
  else
    push=diverged
  fi
else
  push=new
fi

# ---- 점검 -------------------------------------------------------------
head1 "점검 (check.sh)"
if "$HERE/check.sh" --title "$title" --body "$body_file" | sed 's/^/    /'; then check_ok=1; else check_ok=0; fi

# ---- 요청 본문(JSON) ---------------------------------------------------
mkdir -p "$draft_dir"
json_file=$draft_dir/$stem.json
rev_json=$(printf '%s\n' "${rev_ids[@]}" | jq -R 'select(length > 0) | tonumber' | jq -s .)
jq -n --arg sb "$branch" --arg tb "$E111_BASE_BRANCH" --arg t "$title" --rawfile d "$body_file" \
  --arg l "$labels" --argjson ms "${ms_id:-null}" --argjson a "${me_id:-null}" --argjson r "$rev_json" '
  {source_branch: $sb, target_branch: $tb, title: $t, description: $d, labels: $l,
   squash: true, remove_source_branch: true}
  + (if $ms then {milestone_id: $ms} else {} end)
  + (if $a then {assignee_id: $a} else {} end)
  + (if ($r | length) > 0 then {reviewer_ids: $r} else {} end)' >"$json_file"

head1 "MR 미리보기"
printf '  제목     %s\n' "$title"
printf '  대상     %s ← %s\n' "$E111_BASE_BRANCH" "$branch"
printf '  라벨     %s\n' "$labels"
printf '  마일스톤 %s\n' "${ms_title:-(없음)}${ms_id:+ (id $ms_id)}"
printf '  담당자   %s\n' "${me_name:-(조회 실패)}"
printf '  리뷰어   %s\n' "${rev_names[*]:-(없음)}"
printf '  예상     %s\n' "${estimate:-(없음)}"
printf '  병합     squash 켬, 병합 후 source 브랜치 삭제 켬\n'
printf '  본문     %s\n' "$body_file"
printf -- '---------------------------------------------\n'
cat "$body_file"
printf -- '---------------------------------------------\n'
if [[ -z $ms_id ]]; then warn "마일스톤을 정하지 못했다 → --milestone (컨벤션 문서 '마일스톤' 절)"; fi
if ((${#rev_ids[@]} == 0)); then warn "리뷰어가 없다 → --reviewer <username> (승인 인원은 컨벤션 문서 'Merge Request' 절)"; fi
if [[ -z $estimate ]]; then warn "예상 시간이 없다 → --estimate 2h"; fi
if [[ -z $ms_arg && -n $ms_id ]]; then info "마일스톤은 오늘 날짜로 골랐다. 이 작업이 기여하는 마일스톤이 다르면 --milestone"; fi

head1 "실행할 명령"
case $push in
  none) info "push 필요 없음 (origin/$branch 가 HEAD와 같다)" ;;
  diverged) warn "origin/$branch 와 갈라졌다 (rebase 했나?). 스크립트는 강제 push를 하지 않는다. 직접 판단: git push --force-with-lease" ;;
  *) printf '  $ %s\n' "$(e111_cmdline git push -u origin "$branch")" ;;
esac
printf '  $ %s\n' "$(e111_cmdline glab api --hostname "$E111_GL_HOST" --method POST "$E111_GL_API_PROJECT/merge_requests" -H 'Content-Type: application/json' --input "$json_file")"
if [[ -n $estimate ]]; then
  printf '  $ %s\n' "$(e111_cmdline glab api --hostname "$E111_GL_HOST" --method POST "$E111_GL_API_PROJECT/merge_requests/<iid>/time_estimate?duration=$estimate")"
fi

if [[ $APPLY != 1 ]]; then
  head1 "다음"
  info "1) 본문 초안을 고친다: $body_file (AC·검증·리뷰 포인트)"
  info "2) 같은 옵션에 --apply 를 붙여 다시 실행한다"
  info "3) MR을 만든 뒤 Jira는 직접 옮긴다:"
  e111_jira_hint "$key" "In Progress" "$E111_TR_PROGRESS"
  exit 0
fi

# ---- 실행 -------------------------------------------------------------
head1 "실행"
((check_ok)) || die "check.sh 실패 항목이 있다. 고친 뒤 다시 실행한다"
[[ $push != diverged ]] || die "원격 브랜치와 갈라져 있다. 직접 정리한 뒤 다시 실행한다"
[[ -n $ms_id ]] || die "마일스톤이 없다 → --milestone"
if [[ $push != none ]]; then
  git push -u origin "$branch"
fi
resp=$(e111_gl --method POST "$E111_GL_API_PROJECT/merge_requests" -H 'Content-Type: application/json' --input "$json_file") ||
  die "MR 생성 요청이 실패했다 (위 glab 메시지 참고). push는 이미 됐을 수 있다"
iid=$(jq -r '.iid // empty' <<<"$resp")
url=$(jq -r '.web_url // empty' <<<"$resp")
[[ -n $iid ]] || die "MR 생성 응답에 iid가 없다: $(jq -c '.message // .' <<<"$resp")"
pass "MR !$iid 생성: $url"
if [[ -n $estimate ]]; then
  if e111_gl --method POST "$E111_GL_API_PROJECT/merge_requests/$iid/time_estimate?duration=$estimate" >/dev/null; then
    pass "예상 시간 $estimate 기록"
  else
    warn "예상 시간 기록 실패 → MR 코멘트에 /estimate $estimate"
  fi
fi
jq -r '"       라벨 \((.labels // []) | join(", ")) · 마일스톤 \(.milestone.title // "-") · 리뷰어 \([(.reviewers // [])[].username] | join(", "))"' <<<"$resp"

head1 "Jira (직접 옮긴다)"
e111_jira_hint "$key" "In Progress" "$E111_TR_PROGRESS"
