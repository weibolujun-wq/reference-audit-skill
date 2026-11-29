import json
import sys
from pathlib import Path
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
for name,text in json.loads(Path(__file__).with_name("example.json").read_bytes()).items():
    (out/name).write_text(text,encoding="utf-8")
