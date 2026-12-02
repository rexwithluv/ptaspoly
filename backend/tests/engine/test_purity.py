import ast
from pathlib import Path

import ptaspoly_engine

FORBIDDEN = {"fastapi", "sqlalchemy", "starlette", "pymysql", "ptaspoly_api"}


def test_engine_has_no_web_or_db_imports():
    pkg_dir = Path(ptaspoly_engine.__file__).parent
    for path in pkg_dir.glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module]
            for name in names:
                assert name.split(".")[0] not in FORBIDDEN, f"{path.name} imports {name}"
