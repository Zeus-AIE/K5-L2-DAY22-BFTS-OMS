"""Quantitative prelabel noise & correction study (noisy -> before -> after)."""

from __future__ import annotations

from collections import Counter

from oms_lab.qc import check_boxes
from oms_lab.schema import finite_box
from oms_bonus.iaa import compare_oms_annotations, diff_before_after

DEFAULT_LIMITATIONS = [
    "No ground-truth gold XML is available in student workspaces; corrections measure annotator and reviewer changes rather than recall against hidden gold.",
    "Belt labels cannot be benchmarked against SVIRO gold (belt_adjudicated=false) and still require manual image inspection.",
    "Objects missed in both noisy prelabels and final annotations cannot be detected automatically and depend on visual QC.",
    "Cross-stage IoU matching requires IoU >= association_iou (0.50); boxes shifted past 0.50 appear as remove+add pairs.",
]


def _check_summary(payload: dict, seat_map: dict, thresholds: dict, subset: set[str] | None = None) -> dict:
    images = {row["image_uid"]: row for row in payload.get("images", [])}
    boxes = payload.get("boxes", [])
    if subset is not None:
        keep_uids = {uid for uid, row in images.items() if row.get("file_name") in subset}
        images = {uid: row for uid, row in images.items() if uid in keep_uids}
        boxes = [b for b in boxes if b.get("image_uid") in keep_uids]
    issues = check_boxes(boxes, images, seat_map, thresholds)
    by_rule = Counter(row["rule_id"] for row in issues)
    return {
        "n_images": len(images),
        "n_boxes": len(boxes),
        "n_error": sum(1 for row in issues if row["severity"] == "ERROR"),
        "n_review": sum(1 for row in issues if row["severity"] == "REVIEW"),
        "by_rule": dict(sorted(by_rule.items())),
    }


def _file_box_snapshot(payload: dict) -> dict[str, list[dict]]:
    uid_to_name = {row["image_uid"]: row["file_name"] for row in payload.get("images", []) if row.get("file_name")}
    out: dict[str, list[dict]] = {name: [] for name in uid_to_name.values()}
    for box in payload.get("boxes", []):
        fname = uid_to_name.get(box.get("image_uid", ""), box.get("image_uid", ""))
        out.setdefault(fname, []).append(box)
    return out


def run_prelabel_study(
    noisy_payload: dict,
    before_payload: dict,
    after_payload: dict,
    seat_map: dict,
    thresholds: dict,
    *,
    manifest: dict[str, dict] | None = None,
) -> dict:
    """Measure prelabel error types fixed across noisy -> before -> after."""
    del manifest  # reserved for future split-level reporting
    noisy_files = {row["file_name"] for row in noisy_payload.get("images", []) if row.get("file_name")}
    after_files = {row["file_name"] for row in after_payload.get("images", []) if row.get("file_name")}
    scratch_files = sorted(after_files - noisy_files)

    not_present_seats = {
        seat for seat, state in (seat_map.get("seats") or {}).items() if state == "not_present"
    }

    error_progression = {
        "noisy_subset": {
            "noisy": _check_summary(noisy_payload, seat_map, thresholds, noisy_files),
            "before": _check_summary(before_payload, seat_map, thresholds, noisy_files),
            "after": _check_summary(after_payload, seat_map, thresholds, noisy_files),
        },
        "overall": {
            "before": _check_summary(before_payload, seat_map, thresholds),
            "after": _check_summary(after_payload, seat_map, thresholds),
        },
    }

    noisy_vs_after = compare_oms_annotations(
        noisy_payload,
        after_payload,
        thresholds,
        only_images=noisy_files,
        label_a1="noisy",
        label_a2="after",
    )
    noisy_to_after_diff = diff_before_after(
        noisy_payload,
        after_payload,
        thresholds,
        only_images=noisy_files,
    )

    seat_layout_fixed = 0
    seat_reassigned = 0
    label_corrected = 0
    age_corrected = 0
    belt_corrected = 0
    can_review_corrected = 0
    occluded_corrected = 0
    bbox_below_pass_bar = 0

    for item in noisy_vs_after["disagreements"]:
        kind = item["kind"]
        if kind == "seat_mismatch":
            if item.get("a1_value") in not_present_seats and item.get("a2_value") not in not_present_seats:
                seat_layout_fixed += 1
            else:
                seat_reassigned += 1
        elif kind == "label_mismatch":
            label_corrected += 1
        elif kind == "age_mismatch":
            age_corrected += 1
        elif kind == "belt_mismatch":
            belt_corrected += 1
        elif kind == "can_review_mismatch":
            can_review_corrected += 1
        elif kind == "occluded_mismatch":
            occluded_corrected += 1
        elif kind == "low_iou":
            bbox_below_pass_bar += 1

    added_items = noisy_to_after_diff["added_items"]
    removed_items = noisy_to_after_diff["removed_items"]
    child_added = sum(1 for row in added_items if row.get("label") == "person" and row.get("age") == "child")

    noisy_boxes_by_file = _file_box_snapshot(noisy_payload)
    changed_set = set(noisy_to_after_diff["changed_images"])
    unchanged_noisy_images = sorted(
        fname
        for fname in noisy_files
        if fname not in changed_set
        and any(finite_box(b.get("bbox")) for b in noisy_boxes_by_file.get(fname, []))
    )

    before_after_prelabel = diff_before_after(
        before_payload,
        after_payload,
        thresholds,
        only_images=noisy_files,
    )
    before_after_scratch = (
        diff_before_after(
            before_payload,
            after_payload,
            thresholds,
            only_images=set(scratch_files),
        )
        if scratch_files
        else None
    )

    return {
        "n_noisy_images": len(noisy_files),
        "n_scratch_images": len(scratch_files),
        "noisy_images": sorted(noisy_files),
        "scratch_images": scratch_files,
        "error_progression": error_progression,
        "corrections_from_noisy": {
            "seat_layout_fixed": seat_layout_fixed,
            "seat_reassigned": seat_reassigned,
            "label_corrected": label_corrected,
            "age_corrected": age_corrected,
            "belt_corrected": belt_corrected,
            "can_review_corrected": can_review_corrected,
            "occluded_corrected": occluded_corrected,
            "bbox_adjusted": noisy_to_after_diff["moved_total"],
            "bbox_below_pass_bar": bbox_below_pass_bar,
            "missing_object_added": {
                "total": noisy_to_after_diff["added_total"],
                "by_label": noisy_to_after_diff["added_by_label"],
                "child_added": child_added,
            },
            "spurious_box_removed": {
                "total": noisy_to_after_diff["removed_total"],
                "by_label": noisy_to_after_diff["removed_by_label"],
            },
        },
        "unchanged_noisy_images": unchanged_noisy_images,
        "warnings": [
            {
                "rule_id": "B_PRELABEL_UNCHANGED",
                "severity": "REVIEW",
                "file_name": fname,
                "description": f"{fname} in noisy prelabel subset is 100% unchanged in after XML; verify it was inspected.",
            }
            for fname in unchanged_noisy_images
        ],
        "review_effort_comparison": {
            "prelabeled_subset": {
                "n_images": before_after_prelabel["n_images"],
                "n_changed_images": before_after_prelabel["n_changed_images"],
                "added_total": before_after_prelabel["added_total"],
                "removed_total": before_after_prelabel["removed_total"],
                "moved_total": before_after_prelabel["moved_total"],
                "attr_transitions": before_after_prelabel["attr_transitions"],
            },
            "from_scratch_subset": None
            if before_after_scratch is None
            else {
                "n_images": before_after_scratch["n_images"],
                "n_changed_images": before_after_scratch["n_changed_images"],
                "added_total": before_after_scratch["added_total"],
                "removed_total": before_after_scratch["removed_total"],
                "moved_total": before_after_scratch["moved_total"],
                "attr_transitions": before_after_scratch["attr_transitions"],
            },
        },
        "limitations": list(DEFAULT_LIMITATIONS),
    }
