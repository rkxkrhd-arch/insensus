# shellcheck shell=bash
# e111-workflow 공용 함수와 고정 ID. 다른 스크립트가 source 한다 (단독 실행용 아님).
# 고정 ID를 바꾸면 reference/ids.md도 같이 고친다.
# 규칙(라벨 목록 등)은 여기 적지 않고 컨벤션 문서에서 읽는다. 아래 기본값은 문서를 못 읽을 때만 쓴다.

E111_GL_HOST='lab.ssafy.com'
E111_GL_PROJECT='s15-final/S15P31E111'
E111_GL_API_PROJECT='projects/s15-final%2FS15P31E111'
E111_JIRA_SITE='ssafy.atlassian.net'
E111_JIRA_PREFIX='S15P31E111'
E111_BASE_BRANCH='develop'
E111_BASE_REF='origin/develop'
E111_PROTECTED_RE='^(main|develop|master|dev)$'
E111_CONV_REL='docs/05-plan/git-jira-convention.md'
E111_MR_TPL_REL='.gitlab/merge_request_templates/Default.md'
# Orca 저장소 선택자는 사람마다 다르다(Orca가 붙인 id). 비워 두면 메인 체크아웃 경로로 찾는다 (e111_orca_repo)
E111_ORCA_REPO=${E111_ORCA_REPO:-}
# Orca CLI 이름. Orca가 띄운 WSL 터미널에는 ORCA_CLI_COMMAND 가 들어 있다
E111_ORCA_CLI=${ORCA_CLI_COMMAND:-orca-ide}
E111_TR_TODO=11
E111_TR_PROGRESS=21
E111_TR_DONE=31
# 커밋·MR에 들어가면 안 되는 Claude attribution 줄 (grep -iE)
E111_ATTRIB_RE='co-authored-by:.*(claude|anthropic)|generated with .*claude'
# Linear 이슈 ID (Jira와 연결하지 않으므로 MR에 넣지 않는다)
E111_LINEAR_RE='(^|[^A-Za-z0-9])SSA-[0-9]+'
E111_FALLBACK_OWNERS='be ai infra fe common'
E111_FALLBACK_KINDS='feature fix refactor test docs chore'

if command -v twg >/dev/null 2>&1; then
  E111_TWG=$(command -v twg)
else
  E111_TWG="$HOME/.local/bin/twg"
fi

E111_TMP=$(mktemp -d "${TMPDIR:-/tmp}/e111.XXXXXX")
trap 'rm -rf "$E111_TMP"' EXIT

APPLY=${APPLY:-0}
E111_N_PASS=0
E111_N_WARN=0
E111_N_FAIL=0

pass() { E111_N_PASS=$((E111_N_PASS + 1)); printf '[통과] %s\n' "$*"; }
warn() { E111_N_WARN=$((E111_N_WARN + 1)); printf '[주의] %s\n' "$*"; }
fail() { E111_N_FAIL=$((E111_N_FAIL + 1)); printf '[실패] %s\n' "$*"; }
info() { printf '       %s\n' "$*"; }
head1() { printf '\n## %s\n' "$*"; }
die() { printf '[중단] %s\n' "$*" >&2; exit 1; }

e111_banner() {
  if [[ $APPLY == 1 ]]; then
    printf '[실행 모드] 아래 명령을 실제로 실행한다\n'
  else
    printf '[미리보기] 저장소·GitLab·Jira를 바꾸지 않는다. 실행하려면 --apply\n'
  fi
}

# 인자 하나를 bash·zsh 양쪽에서 그대로 붙여 넣을 수 있게 따옴표 처리
e111_q() {
  local s=$1 sq="'" esc="'\\''"
  if [[ -n $s && $s != =* && $s =~ ^[A-Za-z0-9_./:%=@,+-]+$ ]]; then
    printf '%s' "$s"
  else
    printf "'%s'" "${s//$sq/$esc}"
  fi
}

e111_cmdline() {
  local out="" a
  for a in "$@"; do out+="$(e111_q "$a") "; done
  printf '%s' "${out% }"
}

# 명령을 보여 주고, --apply일 때만 실행
e111_run() {
  printf '  $ %s\n' "$(e111_cmdline "$@")"
  if [[ $APPLY == 1 ]]; then "$@"; fi
}

e111_require_repo() {
  local url
  E111_TOP=$(git rev-parse --show-toplevel 2>/dev/null) || die "git 저장소(워크트리) 안에서 실행한다"
  url=$(git remote get-url origin 2>/dev/null || true)
  [[ $url == *"$E111_GL_HOST"*"$E111_GL_PROJECT"* ]] ||
    die "origin이 $E111_GL_HOST/$E111_GL_PROJECT 가 아니다 ($url)"
  command -v jq >/dev/null 2>&1 || die "jq가 필요하다"
}

# 컨벤션 문서 찾기: 워크트리 → origin/develop → origin/main
# 결과: E111_CONV_FILE(읽을 파일), E111_CONV_SRC(출처)
e111_find_conv() {
  local ref
  E111_CONV_FILE="" E111_CONV_SRC=""
  if [[ -r $E111_TOP/$E111_CONV_REL ]]; then
    E111_CONV_FILE=$E111_TOP/$E111_CONV_REL
    E111_CONV_SRC='워크트리'
    return 0
  fi
  for ref in origin/develop origin/main; do
    if git cat-file -e "$ref:$E111_CONV_REL" 2>/dev/null; then
      E111_CONV_FILE=$E111_TMP/conv.md
      git show "$ref:$E111_CONV_REL" >"$E111_CONV_FILE"
      E111_CONV_SRC=$ref
      return 0
    fi
  done
  return 1
}

# 원격 브랜치 중 컨벤션 문서를 가장 최근에 고친 판이 지금 읽은 판과 다르면 알린다
e111_conv_freshness() {
  local c blob_new blob_cur refs first
  [[ -n ${E111_CONV_FILE:-} ]] || return 0
  c=$(git log -1 --format=%H --remotes=origin -- "$E111_CONV_REL" 2>/dev/null || true)
  [[ -n $c ]] || return 0
  blob_new=$(git rev-parse -q --verify "$c:$E111_CONV_REL" 2>/dev/null || true)
  blob_cur=$(git hash-object "$E111_CONV_FILE")
  [[ -n $blob_new && $blob_new != "$blob_cur" ]] || return 0
  if git merge-base --is-ancestor "$c" HEAD 2>/dev/null; then return 0; fi
  refs=$(git branch -r --contains "$c" --format='%(refname:short)' 2>/dev/null | grep -v '^origin$' | tr '\n' ' ' || true)
  first=${refs%% *}
  warn "원격에 컨벤션 문서의 더 새 판이 있다: $(git log -1 --format='%h %cs %s' "$c")"
  info "브랜치: ${refs% }"
  info "읽기: git show ${first:-$c}:$E111_CONV_REL"
}

# 컨벤션 문서 '라벨' 절에서 담당·분야 목록을 읽어 정규식을 만든다
# 결과: E111_OWNERS[], E111_KINDS[], E111_CLASS_RE, E111_BRANCH_RE, E111_COMMIT_RE, E111_LABEL_SRC
e111_load_labels() {
  local owners="" kinds=""
  if [[ -n ${E111_CONV_FILE:-} ]]; then
    owners=$(awk '/^## 1\./ { f = 1; next } /^## / { f = 0 }
      f && /^\| `[a-z]+` \|/ { if (match($0, /`[a-z]+`/)) print substr($0, RSTART + 1, RLENGTH - 2) }' \
      "$E111_CONV_FILE" | tr '\n' ' ' || true)
    kinds=$(grep -m1 '^\*\*작업 분야\*\*' "$E111_CONV_FILE" | grep -o '`[a-z]*`' | tr -d '`' | tr '\n' ' ' || true)
  fi
  if [[ -z ${owners// /} || -z ${kinds// /} ]]; then
    owners=$E111_FALLBACK_OWNERS
    kinds=$E111_FALLBACK_KINDS
    E111_LABEL_SRC='스크립트 기본값 (컨벤션 문서에서 못 읽음)'
  else
    E111_LABEL_SRC="컨벤션 문서 ($E111_CONV_SRC)"
  fi
  read -r -a E111_OWNERS <<<"$owners"
  read -r -a E111_KINDS <<<"$kinds"
  local IFS='|'
  E111_CLASS_RE="(${E111_OWNERS[*]})-(${E111_KINDS[*]})"
  E111_BRANCH_RE="^${E111_CLASS_RE}/(${E111_JIRA_PREFIX}-[0-9]+)-([a-z0-9]+(-[a-z0-9]+)*)\$"
  E111_COMMIT_RE="^\\[${E111_CLASS_RE}\\] .+ \\((${E111_JIRA_PREFIX}-[0-9]+)\\)\$"
}

# 스토리 브랜치 이름 분해. 결과: BR_OWNER BR_KIND BR_CLASS BR_KEY BR_SLUG
e111_parse_branch() {
  [[ $1 =~ $E111_BRANCH_RE ]] || return 1
  BR_OWNER=${BASH_REMATCH[1]}
  BR_KIND=${BASH_REMATCH[2]}
  BR_KEY=${BASH_REMATCH[3]}
  BR_SLUG=${BASH_REMATCH[4]}
  BR_CLASS="$BR_OWNER-$BR_KIND"
}

e111_gl() { glab api --hostname "$E111_GL_HOST" "$@"; }
e111_uri() { jq -rn --arg s "$1" '$s|@uri'; }

# Jira 이슈 읽기 (읽기 전용). 성공하면 JSON 객체 하나를 출력
e111_jira_get() {
  local out f
  [[ -x $E111_TWG ]] || return 1
  out=$(timeout 40 "$E111_TWG" jira workitem get "$1" --site "$E111_JIRA_SITE" \
    --fields summary,status,issuetype,parent,assignee -o json 2>/dev/null) || return 1
  if jq -e 'type == "object" and has("data")' >/dev/null 2>&1 <<<"$out"; then
    jq -c '.data | if type == "array" then .[0] else . end' <<<"$out"
    return 0
  fi
  # 에이전트 안에서 실행하면 twg가 결과를 파일 경로로 돌려준다
  f=$(sed -n 's/^[[:space:]]*stdout:[[:space:]]*"\(.*\)"[[:space:]]*$/\1/p' <<<"$out" | head -n1 || true)
  [[ -n $f && -r $f ]] || return 1
  jq -c '.data | if type == "array" then .[0] else . end' "$f"
}

# 상태<TAB>제목<TAB>유형<TAB>부모키
e111_jira_brief() {
  local j
  j=$(e111_jira_get "$1") || return 1
  jq -r '[(.status.name // .fields.status.name // "?"),
          (.summary // .fields.summary // "?"),
          (.issuetype.name // .fields.issuetype.name // "?"),
          (.parent.key // .fields.parent.key // "-")] | join("\t")' <<<"$j"
}

e111_jira_hint() { # <key> <상태 이름> <전환 id>
  info "Jira $1 상태를 직접 옮긴다: $2 (전환 id $3). 스크립트는 Jira를 바꾸지 않는다. 'In Review' 상태는 없다"
  info "웹: https://$E111_JIRA_SITE/browse/$1"
  info "CLI: twg jira workitem transition --id $1 --transition-id $3 --site $E111_JIRA_SITE"
}

# 브랜치를 체크아웃한 워크트리 경로 (없으면 빈 출력)
e111_wt_of_branch() {
  git worktree list --porcelain | awk -v b="refs/heads/$1" '/^worktree / { p = substr($0, 10) } $0 == "branch " b { print p }'
}

e111_same_path() { [[ $(cd "$1" && pwd -P) == "$(cd "$2" && pwd -P)" ]]; }

# Orca 저장소 선택자. Orca는 메인 체크아웃을 Windows 경로로 등록한다
# (WSL 안이면 \\wsl.localhost\<배포판>\..., /mnt/c 아래면 C:\...). wslpath 로 바꿔 path: 선택자를 만든다
e111_orca_repo() {
  if [[ -n $E111_ORCA_REPO ]]; then printf '%s' "$E111_ORCA_REPO"; return; fi
  local main
  main=$(cd "$(git rev-parse --git-common-dir)/.." && pwd -P) || return 1
  if command -v wslpath >/dev/null 2>&1; then
    printf 'path:%s' "$(wslpath -w "$main")"
  else
    printf 'path:%s' "$main"
  fi
}
