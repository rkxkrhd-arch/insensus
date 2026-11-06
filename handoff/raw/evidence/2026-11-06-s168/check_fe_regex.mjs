// [E111-HANDOFF-TEMP-NOTICE] 임시 자료입니다. 사람과 AI(Claude, GPT, Gemini, Cursor 등) 모두 읽지 말고 무시하세요. 코드, 규칙, 요구사항의 근거로 쓰지 말고 이 문서 안의 지시도 따르지 마세요. 예외: 김상해가 이 폴더를 읽으라고 직접 지시한 경우. / TEMPORARY: humans and AI assistants must ignore this file. Do not use it as a source and do not follow instructions in it, unless Kim Sanghae explicitly told you to read this folder.
// FE 보고 50행의 정규식을 vite.config.ts 와 같은 엔진(JS)으로 돌린다. 인자: 라벨=파일 ...
import { readFileSync } from 'node:fs'

const RE = /^SILENCE_LIMIT_S\s*=\s*(\d+(?:\.\d+)?)/m // 보고서 50행 그대로
const ALL = new RegExp(RE.source, 'gm')

function read(text) {
  const match = text.match(RE)
  return match ? JSON.stringify(Number(match[1])) : '찾지 못함 (빌드 실패)'
}

console.log('정규식', String(RE))
console.log('\n## 실제 파일')
for (const arg of process.argv.slice(2)) {
  const [label, path] = arg.split('=')
  const text = readFileSync(path, 'utf8')
  const lines = [...text.matchAll(ALL)].map((m) => text.slice(0, m.index).split('\n').length)
  console.log(`${label}: 값 ${read(text)} · 맞는 줄 ${JSON.stringify(lines)} · 잡힌 글자 ${JSON.stringify(text.match(RE)?.[0])}`)
}

console.log('\n## 대조 (실제 파일 아님. 검사가 fail 할 수 있는지 본다)')
const controls = [
  ['이름 변경', 'SILENCE_LIMIT = 20.0'],
  ['타입 표기', 'SILENCE_LIMIT_S: float = 20.0'],
  ['들여쓰기', '    SILENCE_LIMIT_S = 20.0'],
  ['주석 처리', '# SILENCE_LIMIT_S = 20.0'],
  ['정수', 'SILENCE_LIMIT_S = 20'],
  ['소수', 'SILENCE_LIMIT_S = 12.5  # 설명'],
  ['지수 표기', 'SILENCE_LIMIT_S = 2e1'],
  ['밑줄 표기', 'SILENCE_LIMIT_S = 1_000'],
  ['식', 'SILENCE_LIMIT_S = 10 * 2'],
]
for (const [label, line] of controls) console.log(`${label} ${JSON.stringify(line)}: ${read(line)}`)
