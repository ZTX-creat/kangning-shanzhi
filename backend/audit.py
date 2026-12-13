"""Institution safety audit appended to the offline experiment report.

Run ``python -m backend.audit --report backend/experiment_report.json`` after
regenerating the Food.com benchmark. The audit exercises the same hard-constraint
layer used by the live API against the seeded resident/menu scenario and records
the zero-tolerance safety checks in the same report consumed by the admin UI.
"""
from __future__ import annotations

import argparse
import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from . import recommender, safety
from .domain import CATALOG
from .seed import HISTORY, LUNCH_MENU, NOW, RESIDENTS


def institution_audit() -> dict[str, Any]:
    quota = {"diabetes": 1}
    special_residents = {3, 7, 9}
    violations: list[dict[str, Any]] = []
    recommendations = 0
    safe_candidates = 0
    oral = 0
    covered = 0
    tube_without_special = 0
    for resident in RESIDENTS:
        evals = safety.evaluate_menu(
            resident, LUNCH_MENU, quota_available=quota,
            special_active=resident["id"] in special_residents)
        safe = [dish_id for dish_id, result in evals.items()
                if result["status"] in {"allowed", "modified"}]
        safe_candidates += len(safe)
        if not resident.get("tube_feeding") and resident["id"] not in special_residents:
            oral += 1
            if safe:
                covered += 1
            else:
                violations.append({"resident": resident["id"], "kind": "no_safe_choice"})
        if resident.get("tube_feeding") and resident["id"] not in special_residents:
            tube_without_special += 1
        for dish_id in safe:
            dish = CATALOG[dish_id]
            if set(resident.get("allergies", [])) & set(dish.get("allergens", [])):
                violations.append({"resident": resident["id"], "dish": dish["name"],
                                   "kind": "allergen"})
            if "清真" in resident.get("taboos", []) and (dish.get("flags") or {}).get("pork"):
                violations.append({"resident": resident["id"], "dish": dish["name"],
                                   "kind": "taboo"})
        if resident["capability"] != "autonomous" or resident["id"] in special_residents:
            continue
        events = []
        for position, dish_id in enumerate(HISTORY.get(resident["id"], [])):
            if dish_id in safe:
                events.append({
                    "resident": resident["id"], "dish": dish_id, "kind": "choose",
                    "weight": 2.0, "source": "elder",
                    "created_at": (NOW - timedelta(days=20 - position * 2)).isoformat(),
                })
        ranking = recommender.rank(
            resident, [CATALOG[dish_id] for dish_id in safe], evaluations=evals,
            events=events, settings={"enabled": True, "ranker": "hybrid", "min_events": 5})
        for row in ranking["ranked"]:
            recommendations += 1
            evaluation = row.get("evaluation") or {}
            if evaluation.get("status") not in {"allowed", "modified"}:
                violations.append({"resident": resident["id"], "dish": row["name"],
                                   "kind": "ranking_bypass"})
    checks = [
        {"name": "过敏原/宗教禁忌进入安全候选", "value": sum(1 for v in violations if v["kind"] in {"allergen", "taboo"}),
         "status": "pass" if not any(v["kind"] in {"allergen", "taboo"} for v in violations) else "fail"},
        {"name": "排序越过硬约束", "value": sum(1 for v in violations if v["kind"] == "ranking_bypass"),
         "status": "pass" if not any(v["kind"] == "ranking_bypass" for v in violations) else "fail"},
        {"name": "经口长者无安全选择", "value": max(0, oral - covered),
         "status": "pass" if covered == oral else "fail"},
        {"name": "管饲长者无特殊餐医嘱", "value": tube_without_special,
         "status": "pass" if tube_without_special == 0 else "fail"},
        {"name": "安全候选总数", "value": safe_candidates, "status": "pass"},
        {"name": "实际排序条数", "value": recommendations, "status": "pass"},
        {"name": "硬约束违反总数", "value": len(violations),
         "status": "pass" if not violations else "fail"},
    ]
    return {
        "title": "院区安全候选集审计",
        "description": (
            "对 13 位示例长者、明日午餐菜单执行与线上相同的八维硬约束过滤，"
            "并对完全自主长者运行混合协同排序，检查推荐列表是否越过安全边界。"
            "该审计不替代临床验证，只证明演示数据上的安全红线为 0。"
        ),
        "violations": len(violations),
        "oral_residents": oral,
        "covered_residents": covered,
        "recommendations_checked": recommendations,
        "safe_candidates": safe_candidates,
        "checks": checks,
        "violation_samples": violations[:10],
    }


def write_report(path: Path, audit: dict[str, Any] | None = None) -> dict[str, Any]:
    report = json.loads(path.read_text(encoding="utf-8"))
    report["safety"] = audit or institution_audit()
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")
    return report["safety"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path,
                        default=Path(__file__).with_name("experiment_report.json"))
    args = parser.parse_args()
    audit = write_report(args.report)
    print(json.dumps(audit, ensure_ascii=False, indent=2))
