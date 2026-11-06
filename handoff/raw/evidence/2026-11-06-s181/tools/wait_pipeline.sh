#!/usr/bin/env bash
# [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# MR !89 의 파이프라인 중 주어진 커밋 것이 끝날 때까지 기다리고 잡 결과를 적는다.
sha=$1; out=$2
api='projects/s15-final%2FS15P31E111'
for _ in $(seq 1 40); do
  read -r id status < <(glab api --hostname lab.ssafy.com "$api/merge_requests/89/pipelines?per_page=5" 2>/dev/null |
    python3 -c "
import json,sys
want=sys.argv[1]
for p in json.load(sys.stdin):
    if p['sha'].startswith(want):
        print(p['id'],p['status']); break
else:
    print('none none')" "$sha")
  case "$status" in success|failed|canceled|skipped) break ;; esac
  sleep 15
done
{
  echo "pipeline $id $status sha=$sha"
  glab api --hostname lab.ssafy.com "$api/pipelines/$id/jobs?per_page=50" | python3 -c "
import json,sys
jobs=json.load(sys.stdin)
for j in sorted(jobs,key=lambda x:x['id']):
    print(j['stage'],j['name'],j['status'],j.get('duration') and round(j['duration'],1),j['id'])
print('frontend-deploy in MR pipeline:',any(j['name']=='frontend-deploy' for j in jobs))"
} | tee "$out"
