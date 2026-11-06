---
name: reference-wsl-pdf-tools
description: WSL 에 poppler 가 없다. pdftoppm·pdfinfo·pdffonts·pdftotext 는 Windows winget 판 .exe 를 전체 경로로 부른다
metadata:
  type: reference
---
> [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.

WSL PATH 에 `pdftoppm` 이 없다. Windows 쪽 winget 판을 쓴다 (11/06 보고서 PDF 검사에서 동작 확인).

`/mnt/c/Users/SSAFY/AppData/Local/Microsoft/WinGet/Packages/oschwartz10612.Poppler_Microsoft.Winget.Source_8wekyb3d8bbwe/poppler-25.07.0/Library/bin/`

- 입력·출력 경로는 `wslpath -w` 로 바꿔 넘긴다. 예: `"$PB/pdftoppm.exe" -r 105 -png "$(wslpath -w a.pdf)" "$(wslpath -w $DIR)\\pg"`
- 파이썬이면 miniforge 의 `fitz`, `pypdfium2` 도 있다.
- zsh 는 따옴표 없는 변수를 낱말로 나누지 않는다. `H="--hostname x"; glab api $H` 는 실패한다.
