# backend/ 를 import 경로에 넣는다. 그래야 tools.floor_scenario 로 부를 수 있다 (tools/e2e_demo/tests/conftest.py 와 같다).

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
