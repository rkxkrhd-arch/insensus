#!/usr/bin/env bash
# e111-workflow / finish.sh — MR 병합 후 정리
# 로컬 스토리 브랜치 삭제, develop 갱신, Jira Done 안내. 기본은 미리보기 (GitLab은 읽기만).
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=_lib.sh
source "$HERE/_lib.sh"

usage() {
  cat <<'EOF'
사용법: finish.sh [<브랜치>] [--force] [--apply]

  MR이 develop에 병합된 뒤 실행한다. 브랜치를 안 주면 현재 브랜치.
  1) GitLab에서 그 브랜치의 MR이 merged인지 확인 (읽기)
  2) git fetch --prune origin
  3) 현재 워크트리가 그 브랜치면 develop(없으면 origin/develop detached)으로 옮기고 develop을 fast-forward
  4) git branch -D <브랜치>  (squash 병합이라 -d는 거부되므로 MR 병합을 확인한 뒤 -D)
  5) Jira를 Done으로 직접 옮기라고 안내 (스크립트는 Jira를 바꾸지 않는다)

옵션:
  --force   MR을 못 찾았거나 병합 전이어도, 로컬에만 있는 커밋이 있어도 진행한다 (주의)
  --apply   실제로 실행한다
EOF
}

force=0
pos=()
while (($#)); do
  case $1 in
    --force) force=1; shift ;;
    --apply) APPLY=1; shift ;;
    -h | --help) usage; exit 0 ;;
    -*) usage >&2; die "알 수 없는 옵션: $1" ;;
    *) pos+=("$1"); shift ;;
  esac
done
((${#pos[@]} <= 1)) || { usage >&2; exit 2; }

e111_require_repo
e111_find_conv || true
e111_load_labels

branch=${pos[0]:-$(git symbolic-ref --quiet --short HEAD || true)}
[[ -n $branch ]] || die "브랜치를 정할 수 없다 (detached HEAD). 브랜치 이름을 인자로 준다"
e111_parse_branch "$branch" || die "스토리 브랜치가 아니다: $branch"
git show-ref --verify -q "refs/heads/$branch" || die "로컬 브랜치가 없다: $branch"
key=$BR_KEY
local_sha=$(git rev-parse "refs/heads/$branch")

e111_banner
printf '브랜치: %s\n' "$branch"

# 위험한 상황: --force면 경고로, 아니면 중단
stop() {
  if ((force)); then warn "$* (--force 라 계속)"; else die "$* (확실하면 --force)"; fi
}

head1 "MR 상태 (GitLab 읽기)"
mr=$(e111_gl "$E111_GL_API_PROJECT/merge_requests?state=all&source_branch=$(e111_uri "$branch")&order_by=updated_at&sort=desc" 2>/dev/null |
  jq -c 'first // empty') || mr=""
if [[ -z $mr ]]; then
  stop "이 브랜치의 MR을 찾지 못했다 (또는 조회 실패)"
else
  jq -r '"       !\(.iid) [\(.state)] \(.title)\n       \(.web_url)"' <<<"$mr"
  state=$(jq -r '.state' <<<"$mr")
  if [[ $state == merged ]]; then
    pass "병합됨 ($(jq -r '.merged_at // "-"' <<<"$mr")) → $(jq -r '.target_branch' <<<"$mr")"
  else
    stop "아직 병합되지 않았다 (상태: $state)"
  fi
  mr_sha=$(jq -r '.sha // empty' <<<"$mr")
  if [[ -n $mr_sha && $mr_sha != "$local_sha" ]]; then
    if ! git cat-file -e "$mr_sha^{commit}" 2>/dev/null; then
      stop "MR의 마지막 커밋(${mr_sha:0:8})이 로컬에 없어 비교할 수 없다"
    elif ! git merge-base --is-ancestor "$local_sha" "$mr_sha"; then
      stop "로컬 브랜치에 MR에 없는 커밋이 $(git rev-list --count "$mr_sha..$local_sha")개 있다. 지우면 사라진다"
    fi
  fi
fi

# 이 브랜치를 어느 워크트리가 쓰고 있나
wt=$(e111_wt_of_branch "$branch")
here=0
if [[ -n $wt ]]; then
  if e111_same_path "$wt" "$E111_TOP"; then
    here=1
  else
    die "이 브랜치는 다른 워크트리에 체크아웃돼 있다: $wt → 그 워크트리에서 실행한다"
  fi
fi
if ((here)) && [[ -n $(git status --porcelain) ]]; then
  if [[ $APPLY == 1 ]]; then die "커밋하지 않은 변경이 있다. 정리한 뒤 실행한다 (stash 쓰지 않음)"; fi
  warn "커밋하지 않은 변경이 있다. --apply 전에 정리한다"
fi

has_dev=0
if git show-ref --verify -q "refs/heads/$E111_BASE_BRANCH"; then has_dev=1; fi
dev_wt=$(e111_wt_of_branch "$E111_BASE_BRANCH")

head1 "정리 명령"
e111_run git fetch --prune origin
if ((here)); then
  if ((has_dev)) && [[ -z $dev_wt ]]; then
    e111_run git switch "$E111_BASE_BRANCH"
    e111_run git merge --ff-only "$E111_BASE_REF"
  else
    if [[ -n $dev_wt ]]; then info "$E111_BASE_BRANCH 는 다른 워크트리($dev_wt)에 있다 → 이 워크트리는 $E111_BASE_REF 에 detached로 둔다"; fi
    if ((has_dev == 0)); then info "로컬 $E111_BASE_BRANCH 가 없다 → $E111_BASE_REF 에 detached로 둔다 (다음 스토리는 start-story.sh)"; fi
    e111_run git switch --detach "$E111_BASE_REF"
  fi
else
  if ((has_dev)); then
    if [[ -z $dev_wt ]]; then
      e111_run git fetch origin "$E111_BASE_BRANCH:$E111_BASE_BRANCH"
    elif e111_same_path "$dev_wt" "$E111_TOP"; then
      e111_run git merge --ff-only "$E111_BASE_REF"
    else
      info "$E111_BASE_BRANCH 는 $dev_wt 에 체크아웃돼 있다 → 거기서 git merge --ff-only $E111_BASE_REF"
    fi
  else
    info "로컬 $E111_BASE_BRANCH 가 없다 → $E111_BASE_REF 만 갱신한다 (위 fetch)"
  fi
fi
e111_run git branch -D "$branch"
if ((here)) && [[ $(git rev-parse --git-dir) != "$(git rev-parse --git-common-dir)" ]]; then
  info "이 워크트리는 할 일이 끝났다 → Orca에서 지운다 (워크트리 선택 후 Ctrl+Shift+Backspace)"
fi

head1 "Jira (직접 옮긴다)"
if brief=$(e111_jira_brief "$key"); then
  IFS=$'\t' read -r j_status j_summary _ _ <<<"$brief"
  info "지금: $j_status · $j_summary"
fi
e111_jira_hint "$key" "Done" "$E111_TR_DONE"
if [[ $APPLY != 1 ]]; then
  again=("$0" "${pos[@]}")
  if ((force)); then again+=(--force); fi
  printf '\n미리보기였다. 실행하려면: %s --apply\n' "$(e111_cmdline "${again[@]}")"
fi
