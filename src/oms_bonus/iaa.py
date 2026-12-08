"""Double-annotation agreement (IAA) and Before/After diff engine."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from oms_lab.match import match_boxes
from oms_lab.pose_score import score_pose
from oms_lab.schema import finite_box, iou_pass_threshold

SWAP_LR_IDS = {
    2: 3, 3: 2,
    4: 5, 5: 4,
    6: 7, 7: 6,
    8: 9, 9: 8,
    10: 11, 11: 10,
    12: 13, 13: 12,
    14: 15, 15: 14,
    16: 17, 17: 16,
}


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Compute Cohen's kappa on discrete label pairs; return None when empty."""
    if not pairs:
        return None
    n = len(pairs)
    po = sum(1 for a, b in pairs if a == b) / n
    c1 = Counter(a for a, _ in pairs)
    c2 = Counter(b for _, b in pairs)
    pe = sum((c1[k] / n) * (c2[k] / n) for k in set(c1) | set(c2))
    if abs(1.0 - pe) < 1e-12:
        return 1.0 if abs(po - 1.0) < 1e-12 else 0.0
    return (po - pe) / (1.0 - pe)


def _norm_attr_value(box: dict, attr: str) -> str:
    val = box.get(attr)
    if val is None:
        return "<missing>"
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val)


def _group_payload_by_file(payload: dict) -> tuple[set[str], dict[str, list[dict]], dict[str, list[dict]]]:
    uid_to_name = {row["image_uid"]: row["file_name"] for row in payload.get("images", []) if row.get("file_name")}
    files = set(uid_to_name.values())
    boxes_by_file: dict[str, list[dict]] = defaultdict(list)
    poses_by_file: dict[str, list[dict]] = defaultdict(list)
    for box in payload.get("boxes", []):
        fname = uid_to_name.get(box.get("image_uid", ""), box.get("image_uid", ""))
        files.add(fname)
        boxes_by_file[fname].append(box)
    for pose in payload.get("poses", []):
        fname = uid_to_name.get(pose.get("image_uid", ""), pose.get("image_uid", ""))
        files.add(fname)
        poses_by_file[fname].append(pose)
    return files, boxes_by_file, poses_by_file


def compare_oms_annotations(
    a1_payload: dict,
    a2_payload: dict,
    thresholds: dict,
    *,
    only_images: set[str] | None = None,
    label_a1: str = "A1",
    label_a2: str = "A2",
) -> dict:
    """Compare two OMS box payloads by file_name using starter IoU matching."""
    files1, boxes1, _ = _group_payload_by_file(a1_payload)
    files2, boxes2, _ = _group_payload_by_file(a2_payload)
    target_files = sorted(only_images) if only_images is not None else sorted(files1 | files2)
    min_iou = float(thresholds["association_iou"])

    attr_names = ("label", "seat", "age", "belt", "occluded", "can_review")
    attr_pairs: dict[str, list[tuple[str, str]]] = {name: [] for name in attr_names}
    attr_mismatches: dict[str, int] = {name: 0 for name in attr_names}

    disagreements: list[dict] = []
    per_image: list[dict] = []
    ious: list[float] = []
    iou_pass = 0
    iou_support = 0
    n_a1 = 0
    n_a2 = 0
    n_matched = 0
    n_only_a1 = 0
    n_only_a2 = 0

    for fname in target_files:
        b1_list = [b for b in boxes1.get(fname, []) if finite_box(b.get("bbox"))]
        b2_list = [b for b in boxes2.get(fname, []) if finite_box(b.get("bbox"))]
        n_a1 += len(b1_list)
        n_a2 += len(b2_list)
        linked = match_boxes(b1_list, b2_list, min_iou=min_iou)
        img_disagreements = 0

        for pair in linked["matches"]:
            n_matched += 1
            b1, b2, pair_iou = pair["gold"], pair["pred"], float(pair["iou"])
            ious.append(pair_iou)

            bar = iou_pass_threshold(b1["bbox"], thresholds)
            if bar is not None:
                iou_support += 1
                if pair_iou + 1e-9 >= bar:
                    iou_pass += 1
                else:
                    img_disagreements += 1
                    disagreements.append(
                        {
                            "severity": "MAJOR",
                            "file_name": fname,
                            "kind": "low_iou",
                            "a1_uid": b1["annotation_uid"],
                            "a2_uid": b2["annotation_uid"],
                            "a1_value": round(pair_iou, 4),
                            "a2_value": bar,
                            "iou": round(pair_iou, 4),
                            "label": b1.get("label"),
                            "seat": b1.get("seat"),
                        }
                    )

            for attr in attr_names:
                if attr in {"age", "belt", "can_review"} and (
                    b1.get("label") != "person" or b2.get("label") != "person"
                ):
                    continue
                if attr == "seat" and (
                    b1.get("label") not in {"person", "child_seat", "item"}
                    or b2.get("label") not in {"person", "child_seat", "item"}
                ):
                    continue
                v1 = _norm_attr_value(b1, attr)
                v2 = _norm_attr_value(b2, attr)
                attr_pairs[attr].append((v1, v2))
                if v1 != v2:
                    attr_mismatches[attr] += 1
                    img_disagreements += 1
                    if attr == "age":
                        sev = "CRITICAL"
                    elif attr == "label":
                        involves_child = (
                            (b1.get("label") == "person" and b1.get("age") == "child")
                            or (b2.get("label") == "person" and b2.get("age") == "child")
                        )
                        sev = "CRITICAL" if involves_child else "MAJOR"
                    elif attr == "seat":
                        sev = "MAJOR"
                    else:
                        sev = "MINOR"
                    disagreements.append(
                        {
                            "severity": sev,
                            "file_name": fname,
                            "kind": f"{attr}_mismatch",
                            "a1_uid": b1["annotation_uid"],
                            "a2_uid": b2["annotation_uid"],
                            "a1_value": v1,
                            "a2_value": v2,
                            "iou": round(pair_iou, 4),
                            "label": b1.get("label"),
                            "seat": b1.get("seat"),
                        }
                    )

        for b1 in linked["unmatched_gold"]:
            n_only_a1 += 1
            img_disagreements += 1
            lbl = b1.get("label")
            sev = "CRITICAL" if lbl == "person" else ("MAJOR" if lbl == "child_seat" else "MINOR")
            disagreements.append(
                {
                    "severity": sev,
                    "file_name": fname,
                    "kind": "only_in_a1",
                    "a1_uid": b1["annotation_uid"],
                    "a2_uid": None,
                    "a1_value": f"{lbl}(seat={b1.get('seat')},age={b1.get('age')})",
                    "a2_value": None,
                    "iou": 0.0,
                    "label": lbl,
                    "seat": b1.get("seat"),
                    "age": b1.get("age"),
                }
            )

        for b2 in linked["unmatched_pred"]:
            n_only_a2 += 1
            img_disagreements += 1
            lbl = b2.get("label")
            sev = "CRITICAL" if lbl == "person" else ("MAJOR" if lbl == "child_seat" else "MINOR")
            disagreements.append(
                {
                    "severity": sev,
                    "file_name": fname,
                    "kind": "only_in_a2",
                    "a1_uid": None,
                    "a2_uid": b2["annotation_uid"],
                    "a1_value": None,
                    "a2_value": f"{lbl}(seat={b2.get('seat')},age={b2.get('age')})",
                    "iou": 0.0,
                    "label": lbl,
                    "seat": b2.get("seat"),
                    "age": b2.get("age"),
                }
            )

        per_image.append(
            {
                "file_name": fname,
                "n_a1": len(b1_list),
                "n_a2": len(b2_list),
                "n_matched": len(linked["matches"]),
                "n_only_a1": len(linked["unmatched_gold"]),
                "n_only_a2": len(linked["unmatched_pred"]),
                "n_disagreements": img_disagreements,
            }
        )

    denom = n_a1 + n_a2
    box_f1 = (2.0 * n_matched / denom) if denom > 0 else 1.0
    attributes = {}
    for attr in attr_names:
        pairs = attr_pairs[attr]
        sup = len(pairs)
        agree = (sum(1 for a, b in pairs if a == b) / sup) if sup > 0 else None
        attributes[attr] = {
            "agreement": None if agree is None else round(agree, 4),
            "kappa": None if (k := cohen_kappa(pairs)) is None else round(k, 4),
            "support": sup,
            "mismatches": attr_mismatches[attr],
        }

    sev_counts = Counter(item["severity"] for item in disagreements)
    return {
        "mode": "oms",
        "labels": {"a1": label_a1, "a2": label_a2},
        "summary": {
            "n_images": len(target_files),
            "n_a1": n_a1,
            "n_a2": n_a2,
            "n_matched": n_matched,
            "n_only_a1": n_only_a1,
            "n_only_a2": n_only_a2,
            "box_f1": round(box_f1, 4),
            "mean_iou": None if not ious else round(sum(ious) / len(ious), 4),
            "min_iou": None if not ious else round(min(ious), 4),
            "iou_pass_rate": None if iou_support == 0 else round(iou_pass / iou_support, 4),
            "iou_support": iou_support,
        },
        "attributes": attributes,
        "severity_counts": {
            "CRITICAL": sev_counts.get("CRITICAL", 0),
            "MAJOR": sev_counts.get("MAJOR", 0),
            "MINOR": sev_counts.get("MINOR", 0),
        },
        "disagreements": disagreements,
        "per_image": per_image,
    }


def _active_map(points: list[dict]) -> dict[int, tuple[float, float]]:
    out = {}
    for pt in points:
        pid = pt.get("id")
        if pid is None or pt.get("state") == "outside":
            continue
        x, y = pt.get("x"), pt.get("y")
        if x is None or y is None:
            continue
        fx, fy = float(x), float(y)
        if math.isfinite(fx) and math.isfinite(fy):
            out[int(pid)] = (fx, fy)
    return out


def _mean_l2(pts1: list[dict], pts2: list[dict]) -> tuple[float | None, int]:
    m1 = _active_map(pts1)
    m2 = _active_map(pts2)
    common = sorted(set(m1) & set(m2))
    if not common:
        return None, 0
    dists = [math.hypot(m1[k][0] - m2[k][0], m1[k][1] - m2[k][1]) for k in common]
    return sum(dists) / len(dists), len(common)


def _swap_point_ids(points: list[dict]) -> list[dict]:
    out = []
    for pt in points:
        nxt = dict(pt)
        if nxt.get("id") is not None:
            nxt["id"] = SWAP_LR_IDS.get(int(nxt["id"]), nxt["id"])
        out.append(nxt)
    return out


def compare_pose_annotations(
    a1_payload: dict,
    a2_payload: dict,
    thresholds: dict,
    *,
    only_images: set[str] | None = None,
    label_a1: str = "A1",
    label_a2: str = "A2",
) -> dict:
    """Compare two Pose 17 payloads by file_name & seat, including LR-swap detection."""
    files1, _, poses1 = _group_payload_by_file(a1_payload)
    files2, _, poses2 = _group_payload_by_file(a2_payload)
    target_files = sorted(only_images) if only_images is not None else sorted(files1 | files2)

    disagreements: list[dict] = []
    pair_summaries: list[dict] = []
    state_hits = state_total = 0
    vis_hits = vis_total = 0.0
    occ_hits = occ_total = 0.0
    all_l2: list[float] = []
    n_a1 = n_a2 = n_matched = n_only_a1 = n_only_a2 = 0
    lr_swaps = 0

    for fname in target_files:
        p1_list = poses1.get(fname, [])
        p2_list = poses2.get(fname, [])
        n_a1 += len(p1_list)
        n_a2 += len(p2_list)

        by_seat1: dict[str, list[dict]] = defaultdict(list)
        by_seat2: dict[str, list[dict]] = defaultdict(list)
        for p in p1_list:
            by_seat1[p.get("seat") or ""].append(p)
        for p in p2_list:
            by_seat2[p.get("seat") or ""].append(p)

        for seat in sorted(set(by_seat1) | set(by_seat2)):
            s1 = by_seat1[seat]
            s2 = by_seat2[seat]
            cands = []
            for i, a in enumerate(s1):
                for j, b in enumerate(s2):
                    dist, cnt = _mean_l2(a.get("points", []), b.get("points", []))
                    sort_d = dist if dist is not None else 1e6
                    cands.append((sort_d, -cnt, i, j))
            cands.sort()
            used1, used2 = set(), set()
            for _d, _nc, i, j in cands:
                if i in used1 or j in used2:
                    continue
                used1.add(i)
                used2.add(j)
                p1, p2 = s1[i], s2[j]
                n_matched += 1

                sc12 = score_pose(p1.get("points", []), p2.get("points", []), thresholds)
                sc21 = score_pose(p2.get("points", []), p1.get("points", []), thresholds)

                st_n = sc12["state_support"]
                st_acc = sc12["state_accuracy"]
                if st_n and st_acc is not None:
                    state_total += st_n
                    state_hits += round(st_acc * st_n)

                if sc12["visible_support"]:
                    vis_total += sc12["visible_support"]
                    vis_hits += (sc12["visible_pck"] or 0.0) * sc12["visible_support"]
                if sc21["visible_support"]:
                    vis_total += sc21["visible_support"]
                    vis_hits += (sc21["visible_pck"] or 0.0) * sc21["visible_support"]

                if sc12["occluded_support"]:
                    occ_total += sc12["occluded_support"]
                    occ_hits += (sc12["occluded_pck"] or 0.0) * sc12["occluded_support"]
                if sc21["occluded_support"]:
                    occ_total += sc21["occluded_support"]
                    occ_hits += (sc21["occluded_pck"] or 0.0) * sc21["occluded_support"]

                mean_l2, common_cnt = _mean_l2(p1.get("points", []), p2.get("points", []))
                if mean_l2 is not None:
                    all_l2.append(mean_l2)

                swapped_l2, swapped_cnt = _mean_l2(p1.get("points", []), _swap_point_ids(p2.get("points", [])))
                lr_swap_suspected = (
                    mean_l2 is not None
                    and swapped_l2 is not None
                    and common_cnt >= 3
                    and swapped_cnt >= 3
                    and swapped_l2 < 0.6 * mean_l2
                    and (mean_l2 - swapped_l2) >= 15.0
                )
                if lr_swap_suspected:
                    lr_swaps += 1
                    disagreements.append(
                        {
                            "severity": "CRITICAL",
                            "file_name": fname,
                            "kind": "pose_lr_swap_between_annotators",
                            "seat": seat,
                            "a1_uid": p1["annotation_uid"],
                            "a2_uid": p2["annotation_uid"],
                            "a1_value": f"mean_l2={mean_l2:.1f}px",
                            "a2_value": f"swapped_l2={swapped_l2:.1f}px",
                        }
                    )
                elif st_acc is not None and st_acc < 0.85:
                    disagreements.append(
                        {
                            "severity": "MAJOR",
                            "file_name": fname,
                            "kind": "pose_state_disagreement",
                            "seat": seat,
                            "a1_uid": p1["annotation_uid"],
                            "a2_uid": p2["annotation_uid"],
                            "a1_value": round(st_acc, 4),
                            "a2_value": 1.0,
                        }
                    )

                pair_summaries.append(
                    {
                        "file_name": fname,
                        "seat": seat,
                        "a1_uid": p1["annotation_uid"],
                        "a2_uid": p2["annotation_uid"],
                        "state_agreement": None if st_acc is None else round(st_acc, 4),
                        "vis_pck": None
                        if (sc12["visible_support"] + sc21["visible_support"]) == 0
                        else round(
                            (
                                (sc12["visible_pck"] or 0.0) * sc12["visible_support"]
                                + (sc21["visible_pck"] or 0.0) * sc21["visible_support"]
                            )
                            / (sc12["visible_support"] + sc21["visible_support"]),
                            4,
                        ),
                        "mean_l2_px": None if mean_l2 is None else round(mean_l2, 2),
                        "swapped_l2_px": None if swapped_l2 is None else round(swapped_l2, 2),
                        "lr_swap_suspected": lr_swap_suspected,
                    }
                )

            for i, p1 in enumerate(s1):
                if i not in used1:
                    n_only_a1 += 1
                    disagreements.append(
                        {
                            "severity": "CRITICAL",
                            "file_name": fname,
                            "kind": "only_in_a1",
                            "seat": seat,
                            "a1_uid": p1["annotation_uid"],
                            "a2_uid": None,
                            "a1_value": f"skeleton(seat={seat})",
                            "a2_value": None,
                        }
                    )
            for j, p2 in enumerate(s2):
                if j not in used2:
                    n_only_a2 += 1
                    disagreements.append(
                        {
                            "severity": "CRITICAL",
                            "file_name": fname,
                            "kind": "only_in_a2",
                            "seat": seat,
                            "a1_uid": None,
                            "a2_uid": p2["annotation_uid"],
                            "a1_value": None,
                            "a2_value": f"skeleton(seat={seat})",
                        }
                    )

    sev_counts = Counter(item["severity"] for item in disagreements)
    return {
        "mode": "pose",
        "labels": {"a1": label_a1, "a2": label_a2},
        "summary": {
            "n_images": len(target_files),
            "n_a1": n_a1,
            "n_a2": n_a2,
            "n_matched": n_matched,
            "n_only_a1": n_only_a1,
            "n_only_a2": n_only_a2,
            "state_agreement": None if state_total == 0 else round(state_hits / state_total, 4),
            "vis_pck": None if vis_total == 0 else round(vis_hits / vis_total, 4),
            "occ_pck": None if occ_total == 0 else round(occ_hits / occ_total, 4),
            "mean_l2_px": None if not all_l2 else round(sum(all_l2) / len(all_l2), 2),
            "lr_swap_suspected_count": lr_swaps,
        },
        "severity_counts": {
            "CRITICAL": sev_counts.get("CRITICAL", 0),
            "MAJOR": sev_counts.get("MAJOR", 0),
            "MINOR": sev_counts.get("MINOR", 0),
        },
        "disagreements": disagreements,
        "pairs": pair_summaries,
    }


def diff_before_after(
    before_oms: dict,
    after_oms: dict,
    thresholds: dict,
    *,
    before_pose: dict | None = None,
    after_pose: dict | None = None,
    only_images: set[str] | None = None,
) -> dict:
    """Summarize added, removed, moved, and attribute-changed objects from before to after."""
    files1, boxes1, _ = _group_payload_by_file(before_oms)
    files2, boxes2, _ = _group_payload_by_file(after_oms)
    target_files = sorted(only_images) if only_images is not None else sorted(files1 | files2)
    min_iou = float(thresholds["association_iou"])

    added_by_label: Counter[str] = Counter()
    removed_by_label: Counter[str] = Counter()
    attr_transitions: Counter[str] = Counter()
    added_items: list[dict] = []
    removed_items: list[dict] = []
    moved_boxes: list[dict] = []
    changed_images: set[str] = set()

    for fname in target_files:
        b1_list = [b for b in boxes1.get(fname, []) if finite_box(b.get("bbox"))]
        b2_list = [b for b in boxes2.get(fname, []) if finite_box(b.get("bbox"))]
        linked = match_boxes(b1_list, b2_list, min_iou=min_iou)

        for pair in linked["matches"]:
            b1, b2, pair_iou = pair["gold"], pair["pred"], float(pair["iou"])
            if pair_iou < 0.995:
                changed_images.add(fname)
                moved_boxes.append(
                    {
                        "file_name": fname,
                        "before_uid": b1["annotation_uid"],
                        "after_uid": b2["annotation_uid"],
                        "label": b2.get("label"),
                        "seat": b2.get("seat"),
                        "iou": round(pair_iou, 4),
                    }
                )
            for attr in ("label", "seat", "age", "belt", "occluded", "can_review"):
                if attr in {"age", "belt", "can_review"} and (
                    b1.get("label") != "person" or b2.get("label") != "person"
                ):
                    continue
                v1 = _norm_attr_value(b1, attr)
                v2 = _norm_attr_value(b2, attr)
                if v1 != v2:
                    changed_images.add(fname)
                    attr_transitions[f"{attr}:{v1}->{v2}"] += 1

        for b1 in linked["unmatched_gold"]:
            changed_images.add(fname)
            lbl = str(b1.get("label") or "unknown")
            removed_by_label[lbl] += 1
            removed_items.append(
                {
                    "file_name": fname,
                    "before_uid": b1["annotation_uid"],
                    "label": lbl,
                    "seat": b1.get("seat"),
                    "age": b1.get("age"),
                }
            )

        for b2 in linked["unmatched_pred"]:
            changed_images.add(fname)
            lbl = str(b2.get("label") or "unknown")
            added_by_label[lbl] += 1
            added_items.append(
                {
                    "file_name": fname,
                    "after_uid": b2["annotation_uid"],
                    "label": lbl,
                    "seat": b2.get("seat"),
                    "age": b2.get("age"),
                }
            )

    result = {
        "n_images": len(target_files),
        "n_changed_images": len(changed_images),
        "changed_images": sorted(changed_images),
        "added_total": len(added_items),
        "added_by_label": dict(sorted(added_by_label.items())),
        "added_items": added_items,
        "removed_total": len(removed_items),
        "removed_by_label": dict(sorted(removed_by_label.items())),
        "removed_items": removed_items,
        "moved_total": len(moved_boxes),
        "moved_boxes": moved_boxes,
        "attr_transitions": dict(sorted(attr_transitions.items())),
    }
    if before_pose is not None and after_pose is not None:
        result["pose_diff"] = compare_pose_annotations(
            before_pose,
            after_pose,
            thresholds,
            only_images=only_images,
            label_a1="before",
            label_a2="after",
        )
    return result
