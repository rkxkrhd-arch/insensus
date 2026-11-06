> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
# Investigator: direct probes (laptop, EC2) + local session transcripts (this PC)

## What I searched
- Laptop (WSL, SSAFY campus network), via rate-limited wrapper (>=6 s apart, logged in requests.log):
  curl -v / ; curl -i /-/health, /api/v4/version, /-/readiness, /users/sign_in, /502.html ;
  glab api --hostname lab.ssafy.com version (stored config) ; git ls-remote --heads origin develop main (stored creds) ;
  monitor: GET /api/v4/version once per 60 s from 16:40:56.
- EC2 k15E111.p.ssafy.io (AWS, other network), via ssh, curl only: /users/sign_in, /api/v4/version ; getent.
- DNS: getent ahosts on both (no request to lab).
- Transcripts: every ~/.claude/projects/*S15P31E111*/**/*.jsonl modified 2026-10-29 (coordinator session 1407f68b + worktree sessions -137, -138, -139, -140 etc.). Extracted tool_use commands with git fetch/push/pull/ls-remote, glab, curl lab.ssafy.com, start-story and their tool_result text; plus background-task notifications and the task output files of the coordinator session.

## Direct evidence (verbatim, with time KST)
1. 14:30:55 -> 14:31:52, session S15P31E111-139-common-config (0149ac88), cmd `... git fetch origin --quiet 2>&1 | tail -2 ...`:
   `error: RPC failed; HTTP 500 curl 22 The requested URL returned error: 500` / `fatal: expected flush after ref listing`  (call lasted ~57 s)
2. 15:11:56 -> written by 15:14:48 (task bpdjrs4ok output file mtime), coordinator session: command includes `git fetch`; tool call exceeded 120 s and moved to background at 15:13:57; output line:
   `fatal: unable to access 'https://lab.ssafy.com/s15-final/S15P31E111.git/': The requested URL returned error: 502`
3. 15:52:21 -> finished by 15:53:45 (task be1k3arcp notification), coordinator session, `git fetch -q origin 2>&1 | tail -2`: exceeded 60 s tool timeout, then:
   `error: RPC failed; HTTP 500 curl 22 The requested URL returned error: 500` / `fatal: expected flush after ref listing`
   (same command then printed open MR list via glab, so the API answered right after — the output lists !58..!53)
4. 16:34:02 -> 16:34:17, coordinator: `glab api ... merge_requests/54 2>/dev/null | python3 -c json.load` -> `JSONDecodeError: Expecting value: line 1 column 1` (stdout not JSON; body not kept)
5. 16:34:45 -> 16:34:54, coordinator: `curl -s -o /dev/null -w "%{http_code} %{time_total}"`:
   `502 0.115520s https://lab.ssafy.com/` ; `502 0.109866s .../api/v4/version` ; `502 0.083008s .../-/health`  (bodies and headers not kept)
6. 16:40:07 (this investigation, laptop) `GET /` -> `HTTP/1.1 302 Found`, `Server: nginx`, `X-Runtime: 0.034822`, `X-Gitlab-Meta: {"correlation_id":"01M639M5002JMZCVK1VBG781MM"...}`, Location /users/sign_in. t_connect 0.062 s, ttfb 0.149 s. -> Rails answered.
7. 16:40:24 /-/health -> 404 `Not Found` with X-Runtime 0.0012 (Rails; IP not in monitoring allowlist). 16:40:30 /api/v4/version -> 401 JSON, X-Runtime 0.019. 16:40:36 /-/readiness -> 404 JSON (Rails). 16:40:42 /users/sign_in -> 200 (SAML login form), X-Runtime 0.036.
8. 16:43:45 `glab api version` -> `{"version":"18.11.5","revision":"626785d5fa9",...,"enterprise":false}` (GitLab CE 18.11.5).
9. 16:43:51 `git ls-remote --heads origin develop main` -> rc=0, 0.59 s, develop b508864, main c22b7d4.
10. 16:44:07 EC2: /users/sign_in 200, X-Runtime 0.027, t_connect 0.008 s; 16:44:13 /api/v4/version 401, X-Runtime 0.019, t_connect 0.004 s.
11. Monitor from 16:40:56 every 60 s: all 401 with X-Runtime (see monitor.log).
12. /502.html (16:4x) -> 404, GitLab-styled 404 page, `Content-Type: text/html`, no X-Runtime -> nginx serves GitLab static error pages itself (error_page, internal). So a GitLab-styled error page body does not by itself show which layer failed.

## Successes interleaved (from transcripts)
- 12:30–12:40 coordinator fetch/glab ok; 12:39:54 glab POST comment !53 ok.
- 14:27:27–14:28:14 sessions -137/-138: glab api MR list/changes ok; 14:28:05 `git fetch -q origin && ...` ok (3 s).
- 14:29:33 -137 `git fetch origin 2>&1 | tail -3` printed nothing (ok); whole call 24 s.
- 14:30:12 -138 `git fetch -q origin && git log ...` printed nothing, no error (ok); call 6 s.
- 14:50:54 -139 fetch ok (3 s). 15:02:20 coordinator fetch ok (6 s).
- 15:04:57–15:05:16 coordinator push: `* [new branch] be-feature/S15P31E111-137/138/139` ok.
- 15:05:41 -139 ls-remote ok; 15:05:53–15:06:00 glab api ok in 3 sessions.
- 15:27:00–15:30:20 glab api (MR create/list) ok; 15:30:16->15:30:20 last coordinator glab ok before failures.
- 15:31:29–15:32:41 start-story -140 + new session branch ok.

## Environment facts
- DNS lab.ssafy.com -> 52.141.26.96 (CNAME ssafygitlab.koreacentral.cloudapp.azure.com), same from laptop and EC2.
- TLS: CN=www.ssafy.com, SAN *.ssafy.com, Sectigo, valid 2025-11-26 .. 2026-12-26, verify ok.
- Front: `Server: nginx`, HTTP/1.1 only (ALPN h2 not accepted).
- Earlier GitLab version: not found in any transcript (no prior `version` call), so we cannot tell if it changed today.

## Gaps
- Bodies/headers of the 500/502 responses were never saved (fetch shows only status; 16:34 curl used -o /dev/null). Cannot tell nginx-origin vs Workhorse-origin 502.
- No transcript evidence of errors before 14:30:55 today; 12:40–14:22 coordinator made no GitLab calls (no data, not "ok").
- Orca terminal (non-Claude) git usage by the user/teammates not scanned.
- Exact recovery minute: between 16:34:54 (last 502) and 16:40:07 (first 302).
