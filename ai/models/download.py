#!/usr/bin/env python3
"""models.yaml 에 적힌 모델을 models/ 아래로 내려받는다.

    python models/download.py            # 전체
    python models/download.py silero_vad.onnx sherpa-onnx-supertonic-3-tts-int8-2026-05-11
"""
import os
import sys
import tarfile
import urllib.request
from pathlib import Path

import yaml

# 교육장 네트워크에서 hf-xet 전송이 멈추는 문제 회피 (gemma-translator 설치 때 확인)
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

MODELS_DIR = Path(__file__).resolve().parent


def _fetch(url: str, target: Path) -> None:
    print(f"[다운로드] {url}")
    tmp = target.with_name(target.name + ".part")
    urllib.request.urlretrieve(url, tmp)
    tmp.replace(target)


def _extract(archive: Path) -> None:
    print(f"[압축 풀기] {archive.name}")
    with tarfile.open(archive) as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(MODELS_DIR, filter="data")  # 압축 파일이 폴더 밖에 쓰지 못하게 막는다
        else:
            for m in tar.getmembers():
                if m.name.startswith(("/", "..")) or ".." in Path(m.name).parts:
                    raise SystemExit(f"압축 파일에 위험한 경로가 있습니다: {m.name}")
            tar.extractall(MODELS_DIR)
    archive.unlink()


def download(entry: dict) -> None:
    target = MODELS_DIR / entry["name"]
    if target.exists():
        print(f"[건너뜀] {entry['name']} (이미 있음)")
        return
    if entry["source"] == "url":
        if entry.get("archive"):
            archive = MODELS_DIR / f"{entry['name']}.{entry['archive']}"
            _fetch(entry["url"], archive)
            _extract(archive)
        else:
            _fetch(entry["url"], target)
    elif entry["source"] == "hf":
        from huggingface_hub import snapshot_download

        print(f"[다운로드] {entry['repo']} → {target}")
        snapshot_download(repo_id=entry["repo"], local_dir=target, allow_patterns=entry.get("patterns"))
    elif entry["source"] == "manual":   # 공개 URL 이 없는 모델 (미세조정 결과 등). 손으로 복사한다
        print(f"[직접 복사] {entry['name']} → {target}\n  {entry.get('note', '').strip()}")
    else:
        raise ValueError(f"알 수 없는 source: {entry['source']}")


def main() -> None:
    with open(MODELS_DIR / "models.yaml", encoding="utf-8") as f:
        entries = yaml.safe_load(f)["models"]
    wanted = set(sys.argv[1:])
    for entry in entries:
        if not wanted or entry["name"] in wanted:
            download(entry)
    print("완료")


if __name__ == "__main__":
    main()
