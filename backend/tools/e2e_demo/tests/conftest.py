# backend/ 를 import 경로에 넣는다. 그래야 tools.e2e_demo 로 부를 수 있다.
# backend/control/tests/conftest.py 와 같은 방식이다.

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
