import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
guide = (root / "content/docs-site/use/adder-from-scratch.md").read_text(encoding="utf-8")
verifier = (root / "scripts/verify-adder-doc").read_text(encoding="utf-8")

shown = {block.strip() for block in re.findall(r"^```\w*[^\n]*\n(.*?)^```", guide, re.S | re.M)}
tested = re.findall(r"^cat > ([\w./]+) <<'(\w+)'\n(.*?)\n\2$", verifier, re.S | re.M)
if not tested:
    sys.exit("No guide files found in scripts/verify-adder-doc")

different = [name for name, _, body in tested if body.strip() not in shown]
if different:
    sys.exit(f"The adder guide and scripts/verify-adder-doc differ: {', '.join(different)}")
print(f"The adder guide matches all {len(tested)} verified files.")
