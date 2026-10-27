#!/usr/bin/env bash
# e111-workflow / start-story.sh — origin/develop에서 스토리 브랜치 만들기
# 기본은 미리보기 (git fetch만 실행). --apply를 주면 브랜치(또는 Orca 워크트리)를 만든다.
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=_lib.sh
source "$HERE/_lib.sh"

usage() {
  cat <<'EOF'
사용법: start-story.sh <JIRA-KEY|번호> <담당-분야> <slug> [옵션] [--apply]

  예) start-story.sh S15P31E111-15 be-feature floor-server
      start-story.sh 15 be-feature floor-server --orca --apply

  브랜치 이름 = <담당-분야>/<JIRA-KEY>-<slug> (형식은 컨벤션 문서 '브랜치' 절)
  기본은 미리보기: git fetch origin develop 만 실행하고 만들 명령을 보여 준다.

옵션:
  --orca              현재 워크트리 대신 Orca 워크트리를 새로 만든다 (Orca 창 안의 터미널에서)
  --wt-name <이름>    Orca 워크트리 이름 (기본: <JIRA-KEY>-<slug>)
  --agent <id>        Orca 워크트리에서 띄울 에이전트 (기본: claude)
  --prompt '<지시>'   그 에이전트에게 줄 첫 지시 (기본: 스킬·컨벤션 문서를 읽고 시작)
  --no-fetch          git fetch 생략
  --no-jira           Jira 조회 생략
  --apply             실제로 만든다
EOF
}

orca=0 wt_name="" agent=claude prompt="" do_fetch=1 use_jira=1
pos=()
while (($#)); do
  case $1 in
    --orca) orca=1; shift ;;
    --wt-name) wt_name=${2:?--wt-name 값이 없다}; shift 2 ;;
    --agent) agent=${2:?--agent 값이 없다}; shift 2 ;;
    --prompt) prompt=${2:?--prompt 값이 없다}; shift 2 ;;
    --no-fetch) do_fetch=0; shift ;;
    --no-jira) use_jira=0; shift ;;
    --apply) APPLY=1; shift ;;
    -h | --help) usage; exit 0 ;;
    -*) usage >&2; die "알 수 없는 옵션: $1" ;;
    *) pos+=("$1"); shift ;;
  esac
done
if ((${#pos[@]} != 3)); then usage >&2; exit 2; fi

key=${pos[0]} class=${pos[1]} slug=${pos[2]}
if [[ $key =~ ^[0-9]+$ ]]; then key="$E111_JIRA_PREFIX-$key"; fi
[[ $key =~ ^${E111_JIRA_PREFIX}-[0-9]+$ ]] || die "Jira 키 형식이 아니다: $key (예: $E111_JIRA_PREFIX-15)"

e111_require_repo
if ! e111_find_conv; then warn "컨벤션 문서를 찾지 못했다. 라벨 목록은 스크립트 기본값을 쓴다"; fi
e111_load_labels
[[ $class =~ ^${E111_CLASS_RE}$ ]] ||
  die "분류 형식이 아니다: $class (담당 ${E111_OWNERS[*]} × 분야 ${E111_KINDS[*]})"
[[ $slug =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]] || die "slug는 영문 소문자 kebab-case: $slug"
branch="$class/$key-$slug"
e111_parse_branch "$branch" || die "브랜치 이름이 형식에 맞지 않는다: $branch"

e111_banner
printf '브랜치: %s\n' "$branch"

if git show-ref --verify -q "refs/heads/$branch"; then
  die "로컬에 이미 있다 → git switch $branch"
fi
if git show-ref --verify -q "refs/remotes/origin/$branch"; then
  die "원격에 이미 있다 → git switch --track origin/$branch"
fi

if ((use_jira)); then
  head1 "Jira $key"
  if brief=$(e111_jira_brief "$key"); then
    IFS=$'\t' read -r j_status j_summary j_type j_parent <<<"$brief"
    info "$j_type · $j_status · $j_summary (부모 $j_parent)"
    info "https://$E111_JIRA_SITE/browse/$key"
    if [[ $j_type != Story ]]; then warn "유형이 Story가 아니다 ($j_type). 브랜치는 스토리에서만 딴다"; fi
    if [[ $j_parent == - ]]; then warn "Parent 에픽이 없다 (컨벤션 문서 '이슈' 절)"; fi
    if [[ $j_summary =~ ^\[([a-z]+)\] && ${BASH_REMATCH[1]} != "$BR_OWNER" ]]; then
      warn "Jira 제목의 담당 [${BASH_REMATCH[1]}] ≠ 브랜치 담당 $BR_OWNER"
    fi
  else
    warn "Jira 조회 실패 (twg). 키가 맞는지 웹에서 확인한다: https://$E111_JIRA_SITE/browse/$key"
  fi
fi

head1 "origin/$E111_BASE_BRANCH 갱신"
if ((do_fetch)); then
  printf '  $ git fetch origin %s   (원격을 읽기만 한다. 미리보기에서도 실행)\n' "$E111_BASE_BRANCH"
  git fetch --quiet origin "$E111_BASE_BRANCH" || die "git fetch 실패"
fi
git rev-parse -q --verify "$E111_BASE_REF^{commit}" >/dev/null || die "$E111_BASE_REF 가 없다"
info "기준: $E111_BASE_REF = $(git log -1 --format='%h %cs %s' "$E111_BASE_REF")"

if ((orca == 0)); then
  head1 "브랜치 만들기 (현재 워크트리: $E111_TOP)"
  if [[ -n $(git status --porcelain) ]]; then
    if [[ $APPLY == 1 ]]; then die "커밋하지 않은 변경이 있다. 먼저 커밋하거나 정리한다 (stash 쓰지 않음)"; fi
    warn "커밋하지 않은 변경이 있다. --apply 전에 커밋하거나 정리한다"
  fi
  e111_run git switch --no-track -c "$branch" "$E111_BASE_REF"
else
  command -v "$E111_ORCA_CLI" >/dev/null 2>&1 ||
    warn "Orca CLI($E111_ORCA_CLI)를 찾지 못했다 → Orca 창 안의 WSL 터미널에서 실행한다"
  orca_repo=$(e111_orca_repo) || die "메인 체크아웃 경로를 찾지 못했다"
  info "Orca 저장소: $orca_repo"
  wt_name=${wt_name:-$key-$slug}
  if git show-ref --verify -q "refs/heads/$wt_name"; then die "브랜치 '$wt_name'이 이미 있다 → --wt-name 으로 다른 이름"; fi
  if [[ -z $prompt ]]; then
    prompt="Jira $key 스토리 작업 워크트리다. 브랜치는 $branch 로 바뀐다. 먼저 e111-workflow 스킬과 docs/05-plan/git-jira-convention.md 를 읽고, git branch --show-current 로 브랜치를 확인한 뒤 시작한다."
  fi
  head1 "Orca 워크트리 만들기"
  info "Orca는 워크트리 이름과 같은 브랜치($wt_name)를 만든다 → 스토리 브랜치로 바꾸고 그 브랜치는 지운다"
  e111_run "$E111_ORCA_CLI" worktree create --name "$wt_name" --repo "$orca_repo" \
    --base-branch "$E111_BASE_REF" --agent "$agent" --prompt "$prompt"
  if [[ $APPLY == 1 ]]; then
    wt_path=$(e111_wt_of_branch "$wt_name")
    [[ -n $wt_path ]] || die "브랜치 '$wt_name'의 워크트리를 찾지 못했다. 새 워크트리에서 직접: git switch --no-track -c $branch $E111_BASE_REF && git branch -D $wt_name"
  else
    wt_path='<새 워크트리 경로>'
  fi
  e111_run git -C "$wt_path" switch --no-track -c "$branch" "$E111_BASE_REF"
  e111_run git -C "$wt_path" branch -D "$wt_name"
fi

head1 "다음"
info "커밋: [$class] <요약> ($key)  ← 형식은 컨벤션 문서 '커밋' 절. Co-Authored-By 줄 금지"
info "점검: $HERE/check.sh"
info "MR:   $HERE/open-mr.sh  (미리보기 → 본문 다듬기 → --apply)"
info "Jira: 지금은 상태를 그대로 둔다. MR을 만들면 In Progress(전환 id $E111_TR_PROGRESS)로 직접 옮긴다"
