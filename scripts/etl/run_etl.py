"""HowToCook 与 SQLite 本地 ETL 统一入口。

用法（项目根目录）：
    python workspace/scripts/etl/run_etl.py
    python workspace/scripts/etl/run_etl.py --only howtocook --out workspace/artifacts
    python workspace/scripts/etl/run_etl.py --only sqlite --sample-size 8

特性：只读源目录；输出不含时间戳与随机量；重复运行字节级一致。
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import etl_paths as paths  # noqa: E402
import howtocook_parser as htc  # noqa: E402
import sqlite_sample as sql  # noqa: E402
import stage2a_export as stage2a  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description="What2Eat 菜谱 ETL")
    parser.add_argument("--source", type=Path, default=paths.HOWTOCOOK_DIR, help="HowToCook 源目录")
    parser.add_argument("--out", type=Path, default=paths.ARTIFACTS_DIR, help="产物目录")
    parser.add_argument("--sqlite", type=Path, default=paths.SQLITE_PATH, help="recipe.sqlite 路径")
    parser.add_argument("--quality-report", type=Path, default=paths.QUALITY_REPORT_PATH)
    parser.add_argument("--sample-size", type=int, default=8, help="SQLite 抽检道数（5~10）")
    parser.add_argument("--commit", default=paths.HOWTOCOOK_COMMIT, help="HowToCook commit 标注")
    parser.add_argument("--only", choices=("howtocook", "sqlite", "all"), default="all")
    args = parser.parse_args(argv)

    if args.out.exists() and not args.out.is_dir():
        parser.error(f"--out 不是目录：{args.out}")

    result = {}

    if args.only in ("howtocook", "all"):
        if not args.source.is_dir():
            parser.error(f"找不到 HowToCook 源目录：{args.source}")
        result["howtocook"] = htc.build_dataset(args.source, args.out, commit=args.commit)
        records = json.loads((args.out / "howtocook_recipes.json").read_text(encoding="utf-8"))
        result["stage2a"] = stage2a.build_artifacts(records, args.out)
        if args.out.resolve() == paths.ARTIFACTS_DIR.resolve():
            index_target = paths.WORKSPACE_DIR / "data" / "recipes_index.js"
            index_target.parent.mkdir(parents=True, exist_ok=True)
            index_target.write_bytes((args.out / "recipes_index.js").read_bytes())

    if args.only in ("sqlite", "all"):
        if not args.sqlite.exists():
            parser.error(f"找不到 SQLite：{args.sqlite}")
        if not 5 <= args.sample_size <= 10:
            parser.error("--sample-size 必须在 5~10 之间（DEV-1-01 只授权抽检）")
        result["sqlite"] = sql.build_artifacts(
            SQLITE_SOURCE=args.sqlite,
            out_dir=args.out,
            sample_size=args.sample_size,
            quality_report_path=args.quality_report,
        )

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
