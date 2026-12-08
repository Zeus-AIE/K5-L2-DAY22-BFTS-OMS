"""Review-log coverage audit and QC4 evidence aggregation (never auto-fills answers)."""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

from oms_lab.qc import pose_scope

REVIEW_LOG_COLUMNS = ("image", "issue", "status", "reason", "reviewer")

QC4_QUESTIONS = (
    (1, "Mọi person kể cả trẻ đã có box?"),
    (2, "Mọi child_seat kể cả ghế trống đã có box?"),
    (3, "Seat đúng seat map và trùng ghế có lý do?"),
    (4, "Age có căn cứ và ca nghi trẻ đã can_review?"),
    (5, "Belt khớp bằng chứng nhìn thấy?"),
    (6, "Item đủ cỡ và không phải bộ phận xe?"),
    (7, "Box ôm phần nhìn thấy và occluded đúng?"),
    (8, "Đã lưu và export XML đủ thuộc tính?"),
)


def load_review_log(path: Path) -> list[dict[str, str]]:
    """Read qc/review_log.csv using the same delimiter and header contract as oms_lab."""
    if not Path(path).is_file():
        raise FileNotFoundError(path)
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as stream:
            header = stream.readline()
            stream.seek(0)
            delimiter = ";" if ";" in header else ","
            reader = csv.DictReader(stream, delimiter=delimiter, strict=True)
            if tuple(reader.fieldnames or ()) != REVIEW_LOG_COLUMNS:
                raise ValueError(f"{path}: expected header {','.join(REVIEW_LOG_COLUMNS)}")
            rows = []
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"{path}: wrong number of columns at line {reader.line_num}")
                rows.append({key: value.strip() for key, value in row.items()})
            return rows
    except (csv.Error, UnicodeError) as exc:
        raise ValueError(f"{path}: invalid UTF-8 CSV ({exc})") from exc


def audit_review_coverage(
    starter_issues: list[dict],
    bonus_issues: list[dict],
    review_log_rows: list[dict[str, str]],
    iaa_disagreements: list[dict] | None = None,
) -> dict:
    """Compare actionable QA/IAA findings against qc/review_log.csv rows."""
    by_image: dict[str, list[dict]] = defaultdict(list)

    for source, issues in (("starter", starter_issues), ("bonus", bonus_issues)):
        for row in issues:
            if row.get("severity") not in {"ERROR", "REVIEW"}:
                continue
            fname = row.get("file_name") or ""
            if not fname or row.get("rule_id") == "B_CVAT_METADATA_PRESENT":
                continue
            by_image[fname].append(
                {
                    "source": source,
                    "severity": row["severity"],
                    "code": row["rule_id"],
                    "description": row.get("description", ""),
                }
            )

    for item in iaa_disagreements or []:
        if item.get("severity") not in {"CRITICAL", "MAJOR"}:
            continue
        fname = item.get("file_name") or ""
        if not fname:
            continue
        by_image[fname].append(
            {
                "source": "iaa",
                "severity": item["severity"],
                "code": item["kind"],
                "description": f"{item.get('a1_value')} vs {item.get('a2_value')}",
            }
        )

    logged_by_image: dict[str, list[dict[str, str]]] = defaultdict(list)
    open_log_rows: list[dict[str, str]] = []
    for row in review_log_rows:
        img = row.get("image") or ""
        if img:
            logged_by_image[img].append(row)
        if row.get("status", "").casefold() == "open":
            open_log_rows.append(row)

    flagged_images = sorted(by_image.keys())
    documented_images = [img for img in flagged_images if img in logged_by_image]
    undocumented_images = [img for img in flagged_images if img not in logged_by_image]
    undocumented_items = [
        {"file_name": img, **entry}
        for img in undocumented_images
        for entry in by_image[img]
    ]

    coverage = (
        1.0 if not flagged_images else round(len(documented_images) / len(flagged_images), 4)
    )
    return {
        "n_flagged_images": len(flagged_images),
        "n_documented_images": len(documented_images),
        "n_undocumented_images": len(undocumented_images),
        "image_coverage_rate": coverage,
        "documented_images": documented_images,
        "undocumented_images": undocumented_images,
        "undocumented_items": undocumented_items,
        "n_review_log_rows": len(review_log_rows),
        "n_open_log_rows": len(open_log_rows),
        "open_log_rows": open_log_rows,
    }


def _files_for_rules(issues: list[dict], rule_ids: set[str], images: dict[str, dict]) -> list[str]:
    names = set()
    for row in issues:
        if row.get("rule_id") in rule_ids:
            fname = row.get("file_name") or images.get(row.get("image_uid", ""), {}).get("file_name", "")
            if fname:
                names.add(fname)
    return sorted(names)


def _counts_for_rules(issues: list[dict], rule_ids: set[str]) -> dict[str, int]:
    cnt = Counter(row.get("rule_id") for row in issues if row.get("rule_id") in rule_ids)
    return {k: v for k, v in sorted(cnt.items()) if k}


def build_qc4_evidence(
    images: dict[str, dict],
    boxes: list[dict],
    poses: list[dict],
    starter_issues: list[dict],
    bonus_issues: list[dict],
    *,
    manifest: dict[str, dict] | None = None,
    meta_files: list[str] | None = None,
) -> list[dict]:
    """Assemble per-item quantitative evidence for all 8 QC4 questions."""
    all_issues = [*starter_issues, *bonus_issues]
    persons = [b for b in boxes if b.get("label") == "person"]
    children = [b for b in persons if b.get("age") == "child"]
    child_seats = [b for b in boxes if b.get("label") == "child_seat"]
    items = [b for b in boxes if b.get("label") == "item"]
    belt_counts = Counter(str(b.get("belt") or "<missing>") for b in persons)
    occ_boxes = sum(1 for b in boxes if b.get("occluded") is True)
    pose_scopes = Counter(pose_scope(p.get("points", [])) for p in poses)

    child_seat_img_uids = {b["image_uid"] for b in child_seats}
    person_img_uids = {b["image_uid"] for b in persons}
    empty_child_seats = [
        images.get(b["image_uid"], {}).get("file_name", b["image_uid"])
        for b in child_seats
        if not any(
            p["image_uid"] == b["image_uid"] and p.get("seat") == b.get("seat") and p.get("age") == "child"
            for p in persons
        )
    ]

    rule_sets = {
        1: {"B_POSE_MISSING_PERSON", "B_DUP_OVERLAP_BOX"},
        2: {"B_CHILD_NO_SEAT_HINT"},
        3: {"E_SEAT_LAYOUT", "R_DUP_SEAT", "R_CHILD_DRIVER", "B_SEAT_BAND_HINT", "B_POSE_BOX_MISMATCH"},
        4: {"R_CHILD_REVIEW_FLAG", "R_PENDING"},
        5: {"R_BELT_OCC"},
        6: {"R_SMALL_ITEM"},
        7: {"E_BBOX", "R_BELT_OCC"},
        8: {"E_SCHEMA", "E_POSE_IDS", "E_POSE_GEOM", "B_CVAT_METADATA_PRESENT", "B_POSE_COUNT_MISMATCH"},
    }

    stats_by_item = {
        1: {
            "person_boxes": len(persons),
            "images_with_person": len(person_img_uids),
            "pose_skeletons": len(poses),
            "pose_scopes": dict(pose_scopes),
            "note": "Manual visual check required for missed people in raw images.",
        },
        2: {
            "child_seat_boxes": len(child_seats),
            "images_with_child_seat": len(child_seat_img_uids),
            "empty_child_seat_images": sorted(set(empty_child_seats)),
        },
        3: {
            "seat_distribution": dict(Counter(str(b.get("seat") or "<missing>") for b in boxes)),
            "dup_seat_cases": sum(1 for r in all_issues if r.get("rule_id") == "R_DUP_SEAT"),
        },
        4: {
            "child_boxes": len(children),
            "child_can_review_true": sum(1 for b in children if b.get("can_review") is True),
            "adult_can_review_true": sum(1 for b in persons if b.get("age") == "adult" and b.get("can_review") is True),
        },
        5: {
            "belt_distribution": dict(sorted(belt_counts.items())),
            "note": "Gold has belt_adjudicated=false; reviewer must verify belt visibility in images.",
        },
        6: {
            "item_boxes": len(items),
            "small_item_flags": sum(1 for r in all_issues if r.get("rule_id") == "R_SMALL_ITEM"),
        },
        7: {
            "total_boxes": len(boxes),
            "occluded_boxes": occ_boxes,
        },
        8: {
            "n_images_in_bundle": len(images),
            "manifest_images": len(manifest or {}),
            "meta_files_present": list(meta_files or []),
            "schema_errors": sum(
                1 for r in starter_issues if r.get("severity") == "ERROR" and r.get("rule_id", "").startswith("E_")
            ),
        },
    }

    evidence = []
    for item_id, question in QC4_QUESTIONS:
        rset = rule_sets[item_id]
        evidence.append(
            {
                "item": item_id,
                "question": question,
                "manual_verification_required": True,
                "stats": stats_by_item[item_id],
                "issue_counts": _counts_for_rules(all_issues, rset),
                "flagged_files": _files_for_rules(all_issues, rset, images),
            }
        )
    return evidence
