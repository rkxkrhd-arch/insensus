# 인계: 자체망 1회차 시험 보고서 (11/10 18:05)

**이 브랜치는 merge 하지 않는다.** 집에서 이어 하려고 올린 임시 자료다. MR 도 열지 않는다.

11/11 최종판, PDF 포함: `E111_자체망시험_1110.pdf`(7쪽, tectonic 11/10 18:06)와 그 PDF 를 만든 `tex/softap.tex`, 최종 `REPORT.md` 로 덮어썼다. 아래 「다음 할 일」 1~3 은 끝났다.

## 어디까지 했나
- 자료 모으기 끝: 두 단말 hotspot 폴더, journal(백엔드·NM·mosquitto·커널·sudo·sshd), logship·EC2 파일, Loki 쿼리, pid 별 utt_trace, 발언권 표, 텔레메트리 CSV.
- 대시보드 캡처 끝: `figs/`. EC2 와 같은 jsonl 을 노트북 Grafana 13.2.5 에 띄워 찍었다. 컨테이너는 지웠다.
- `REPORT.md` 초안 끝(결론, 시간선, 근거, 부족했던 점 9개, 고도화 7개, 사실과 다른 곳, 확인하지 않은 것).
- `tex/softap.tex` 를 썼다. **컴파일은 아직 안 했다.**

## 다음 할 일
1. `tex/` 에서 `tectonic softap.tex` → 결과를 `E111_자체망시험_1110.pdf` 로. 원래 자리는 `~/1557591/job/projects/S15P31E111/reports/2026-11-10/softap/`, Downloads 에도 사본.
2. 렌더 검사: pdftoppm 으로 쪽마다 PNG → 넘침·깨짐(시간선 그림의 글자 겹침, 표 칸 넘침) 확인. WSL 이면 Windows winget 판 pdftoppm.exe 를 전체 경로로 부른다.
3. REPORT.md 끝 줄 DONE 은 이미 있다. PDF 경로를 확인한 뒤 끝낸다.

## 집에서 이어 하는 법
```bash
git fetch && git switch softap-report-1110
cd tmp-softap-report-1110
claude   # DIRECTIVE.md 와 HANDOFF.md 를 먼저 읽게 한다
```
원래 자료 경로(학교 노트북): `~/1557591/job/projects/S15P31E111/evidence/2026-11-10-softap-report/`, TeX 은 `~/1557591/job/projects/S15P31E111/reports/2026-11-10/softap/`.

## 비밀 검사 (push 전)
- `grep -rniE 'psk|passw|token|secret|private key|BEGIN .*KEY|EC2_KEY|ec2\.env|authorization'` 결과: 낱말만 있다. NM 로그의 PSK 값은 `<hidden>`, sudo 로그는 실패 문구뿐이다. PSK·비밀번호·토큰·키 내용은 없다.
- 지운 것: sshd 로그의 노트북 공개키 지문(`SHA256:…` → `SHA256:<지움>`, 36곳).
- 원본 REPORT.md·tex 에서 sudo 입력란에 무엇을 치는지 드러내던 문구를 지웠다.
- 남긴 것: 사설 IP(192.168.30.x, 10.42.0.x), 단말 계정 이름(ssafy-0N), DIRECTIVE.md 의 `ec2.env` 경로 줄(값 없음).
- 10MB 넘는 파일: 없음(전체 5.6MB).

## 브랜치
https://lab.ssafy.com/s15-final/S15P31E111/-/tree/softap-report-1110 (커밋 해시는 `git log -1`)
