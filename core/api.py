"""
core/api.py - JSON endpoints for teammates, tests and evaluation scripts.

Owner: tech lead (Stewart).

    GET /api/landmarks         the landmark list
    GET /api/cases             cases (sorted by health risk); ?status=New&include_duplicates=1
    GET /api/cases/{ref}       one case with photos, history and duplicates
    GET /api/hotspots          landmarks that are hotspots right now
    GET /api/stats             numbers for the success indicators (reports per week, time to clear, ...)
"""

from datetime import timedelta

from fastapi import APIRouter, HTTPException

from core import cases, config

router = APIRouter(prefix="/api")


@router.get("/landmarks")
def landmarks():
    return cases.get_landmarks()


@router.get("/cases")
def case_list(status: str = "", include_duplicates: bool = False):
    return cases.list_cases(status=status or None, include_duplicates=include_duplicates)


@router.get("/cases/{ref}")
def case_detail(ref: str):
    case = cases.get_case(ref)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.get("/hotspots")
def hotspots():
    names = {l["id"]: l for l in cases.get_landmarks(active_only=False)}
    return [{"landmark_id": lid, "number": names[lid]["number"], "name": names[lid]["name"], "cases_in_window": n,
             "window_days": config.HOTSPOT_WINDOW_DAYS}
            for lid, n in sorted(cases.current_hotspots().items(), key=lambda item: -item[1])]


@router.get("/stats")
def stats():
    """The measurable success indicators from the project plan, worked out from the database."""
    all_cases = cases.list_cases(include_duplicates=True)
    main_cases = [c for c in all_cases if not c["duplicate_of"]]
    resolved = [c for c in main_cases if c["status"] == "Resolved"]
    hours = [h for h in (cases.hours_to_clear(c) for c in resolved) if h is not None]
    week_ago = (config.now() - timedelta(days=7)).isoformat()
    tagged = [c for c in all_cases if c["ai_tag"]]
    corrected = [c for c in tagged if c["final_tag"] and c["final_tag"] != c["ai_tag"]]
    return {
        "reports_total": len(all_cases),
        "cases_after_merging_duplicates": len(main_cases),
        "duplicates_merged": len(all_cases) - len(main_cases),
        "reports_last_7_days": sum(1 for c in all_cases if c["created_at"] >= week_ago),
        "open_cases": sum(1 for c in main_cases if c["is_open"]),
        "resolved_cases": len(resolved),
        "average_hours_to_clear": round(sum(hours) / len(hours), 1) if hours else None,
        "returned_within_14_days": sum(1 for c in main_cases if c["returned"]),
        "recurrence_rate": round(sum(1 for c in main_cases if c["returned"]) / len(main_cases), 3) if main_cases else None,
        "hotspots_now": len(cases.current_hotspots()),
        "ai_tagged": len(tagged),
        "ai_labels_corrected_by_jmb": len(corrected),
        "assisted_reports": sum(1 for c in all_cases if c["source"] == "assisted"),
        "data_completeness": round(sum(1 for c in all_cases if c["landmark_id"] and c["created_at"] and c["status"])
                                   / len(all_cases), 3) if all_cases else None,
    }
