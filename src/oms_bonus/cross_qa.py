"""Cross-task geometric and structural QA checks extending oms_lab."""

from __future__ import annotations

import math
from collections import defaultdict
from pathlib import Path

from defusedxml import ElementTree as ET

from oms_lab.match import iou
from oms_lab.normalize import load_manifest_by_name, normalize_xml
from oms_lab.qc import pose_scope
from oms_lab.schema import finite_box

SYMMETRIC_PAIRS = ((2, 3), (4, 5), (6, 7), (12, 13))


def has_cvat_metadata(path: Path) -> bool:
    """Safely inspect a CVAT XML file to check whether a <meta> block is present."""
    raw = Path(path).read_bytes()
    upper = raw.upper()
    if b"<!ENTITY" in upper or b"<!DOCTYPE" in upper:
        raise ValueError(f"rejected XML with doctype/entity: {path}")
    root = ET.fromstring(raw, forbid_dtd=True)
    if root.tag != "annotations":
        raise ValueError(f"not a CVAT annotations file: {path}")
    return root.find("meta") is not None


def load_cvat_bundle(
    oms_path: Path,
    pose_path: Path | None = None,
    manifest_path: Path | None = None,
) -> dict:
    """Load OMS (and optional Pose) CVAT XMLs into one unified normalized bundle."""
    if manifest_path is not None and not Path(manifest_path).is_file():
        raise FileNotFoundError(manifest_path)
    manifest = load_manifest_by_name(manifest_path) if manifest_path else {}

    images_by_uid: dict[str, dict] = {}
    boxes: list[dict] = []
    poses: list[dict] = []
    warnings: list[dict] = []
    provenance: list[dict] = []
    meta_files: list[str] = []

    sources = [Path(oms_path)]
    if pose_path is not None:
        sources.append(Path(pose_path))

    for src in sources:
        if not src.is_file():
            raise FileNotFoundError(src)
        if has_cvat_metadata(src):
            meta_files.append(src.name)
        payload = normalize_xml(src, manifest, reject_metadata=False)
        for row in payload["images"]:
            uid = row["image_uid"]
            if uid not in images_by_uid:
                images_by_uid[uid] = dict(row)
        boxes.extend(payload["boxes"])
        poses.extend(payload["poses"])
        warnings.extend(payload["warnings"])
        provenance.append(payload["provenance"])

    return {
        "images": list(images_by_uid.values()),
        "images_by_uid": images_by_uid,
        "boxes": boxes,
        "poses": poses,
        "warnings": warnings,
        "manifest": manifest,
        "meta_files": meta_files,
        "provenance": provenance,
    }


def _issue(
    rule_id: str,
    severity: str,
    image_uid: str,
    file_name: str,
    annotation_uids: list[str],
    description: str,
    *,
    seat: str = "",
    **extra,
) -> dict:
    row = {
        "rule_id": rule_id,
        "severity": severity,
        "image_uid": image_uid,
        "file_name": file_name,
        "annotation_uids": list(annotation_uids),
        "seat": seat,
        "description": description,
        "status": "open",
    }
    row.update(extra)
    return row


def _is_active_point(pt: dict) -> bool:
    if pt.get("state") == "outside":
        return False
    x, y = pt.get("x"), pt.get("y")
    if x is None or y is None:
        return False
    return math.isfinite(float(x)) and math.isfinite(float(y))


def _point_in_padded_box(x: float, y: float, bbox: list[float]) -> bool:
    x1, y1, x2, y2 = (float(v) for v in bbox)
    bw = max(0.0, x2 - x1)
    bh = max(0.0, y2 - y1)
    pad_x = max(12.0, 0.10 * bw)
    pad_y = max(12.0, 0.10 * bh)
    return (x1 - pad_x) <= x <= (x2 + pad_x) and (y1 - pad_y) <= y <= (y2 + pad_y)


def _pose_box_coverage(points: list[dict], bbox: list[float]) -> float | None:
    active = [(float(pt["x"]), float(pt["y"])) for pt in points if _is_active_point(pt)]
    if not active:
        return None
    inside = sum(1 for x, y in active if _point_in_padded_box(x, y, bbox))
    return inside / len(active)


def _hip_midpoint_x(pose: dict) -> float | None:
    by_id = {pt.get("id"): pt for pt in pose.get("points", [])}
    p12, p13 = by_id.get(12), by_id.get(13)
    if p12 and p13 and _is_active_point(p12) and _is_active_point(p13):
        return 0.5 * (float(p12["x"]) + float(p13["x"]))
    return None


def check_cross_qa(
    images: dict[str, dict],
    boxes: list[dict],
    poses: list[dict],
    seat_map: dict,
    thresholds: dict,
    *,
    manifest: dict[str, dict] | None = None,
    meta_files: list[str] | None = None,
) -> list[dict]:
    """Run cross-task (OMS <-> Pose) and geometric sanity checks."""
    del thresholds  # reserved for future threshold extensions while keeping a uniform signature
    issues: list[dict] = []

    if meta_files:
        for fname in meta_files:
            issues.append(
                _issue(
                    "B_CVAT_METADATA_PRESENT",
                    "REVIEW",
                    "",
                    fname,
                    [],
                    f"{fname} contains CVAT <meta>; run `python -m oms_lab strip-metadata` before commit.",
                )
            )

    boxes_by_img: dict[str, list[dict]] = defaultdict(list)
    person_boxes_by_img: dict[str, list[dict]] = defaultdict(list)
    for box in boxes:
        uid = box["image_uid"]
        boxes_by_img[uid].append(box)
        if box.get("label") == "person":
            person_boxes_by_img[uid].append(box)

    poses_by_img: dict[str, list[dict]] = defaultdict(list)
    for pose in poses:
        poses_by_img[pose["image_uid"]].append(pose)

    matched_pose_by_box_uid: dict[str, tuple[float, dict]] = {}

    # 1. Pose <-> OMS box alignment, LR orientation, zero-visible coords, and scope
    for pose in poses:
        uid = pose["image_uid"]
        fname = images.get(uid, {}).get("file_name", "")
        seat = pose.get("seat") or ""
        p_uid = pose["annotation_uid"]
        img_persons = [b for b in person_boxes_by_img.get(uid, []) if finite_box(b.get("bbox"))]
        same_seat = [b for b in img_persons if (b.get("seat") or "") == seat]

        best_same_cov: float | None = None
        best_same_box: dict | None = None
        for box in same_seat:
            cov = _pose_box_coverage(pose.get("points", []), box["bbox"])
            if cov is not None and (best_same_cov is None or cov > best_same_cov):
                best_same_cov = cov
                best_same_box = box

        if best_same_box is not None and best_same_cov is not None and best_same_cov >= 0.70:
            prev = matched_pose_by_box_uid.get(best_same_box["annotation_uid"])
            if prev is None or best_same_cov > prev[0]:
                matched_pose_by_box_uid[best_same_box["annotation_uid"]] = (best_same_cov, pose)

        # Find best alternative person box on another seat if same-seat fails
        alt_box: dict | None = None
        alt_cov = 0.0
        for box in img_persons:
            if (box.get("seat") or "") == seat:
                continue
            cov = _pose_box_coverage(pose.get("points", []), box["bbox"])
            if cov is not None and cov >= 0.70 and cov > alt_cov:
                alt_cov = cov
                alt_box = box

        if not same_seat:
            extra = {}
            hint = ""
            if alt_box is not None:
                extra["suggested_seat"] = alt_box.get("seat")
                hint = f" Keypoints align with person {alt_box['annotation_uid']} at seat {alt_box.get('seat')} ({alt_cov:.0%})."
            issues.append(
                _issue(
                    "B_POSE_BOX_MISMATCH",
                    "ERROR",
                    uid,
                    fname,
                    [p_uid],
                    f"Pose skeleton {p_uid} has seat={seat!r}, which has no matching person box in OMS.{hint}",
                    seat=seat,
                    **extra,
                )
            )
        elif best_same_cov is not None and best_same_cov < 0.70:
            extra = {"coverage": round(best_same_cov, 3)}
            hint = ""
            if alt_box is not None:
                extra["suggested_seat"] = alt_box.get("seat")
                hint = f" Keypoints align with seat {alt_box.get('seat')} ({alt_cov:.0%})."
            issues.append(
                _issue(
                    "B_POSE_BOX_MISMATCH",
                    "ERROR",
                    uid,
                    fname,
                    [p_uid],
                    f"Only {best_same_cov:.0%} of active keypoints lie inside person box at seat {seat!r}.{hint}",
                    seat=seat,
                    **extra,
                )
            )

        # B_POSE_LR_SWAP (even IDs = image-right, odd IDs = image-left)
        by_id = {pt.get("id"): pt for pt in pose.get("points", [])}
        inverted = 0
        normal = 0
        inverted_pairs: list[str] = []
        for even_id, odd_id in SYMMETRIC_PAIRS:
            pe, po = by_id.get(even_id), by_id.get(odd_id)
            if pe and po and _is_active_point(pe) and _is_active_point(po):
                xe, xo = float(pe["x"]), float(po["x"])
                if xe < xo - 8.0:
                    inverted += 1
                    inverted_pairs.append(f"{even_id}/{odd_id}")
                elif xe > xo + 8.0:
                    normal += 1
        if inverted >= 2 and inverted > normal:
            issues.append(
                _issue(
                    "B_POSE_LR_SWAP",
                    "REVIEW",
                    uid,
                    fname,
                    [p_uid],
                    f"Even/odd keypoint pairs {inverted_pairs} are horizontally inverted; verify image-left/right convention.",
                    seat=seat,
                    inverted_pairs=inverted_pairs,
                )
            )

        # B_POSE_ZERO_VISIBLE
        zero_ids = [
            pt.get("id")
            for pt in pose.get("points", [])
            if pt.get("state") in {"visible", "occluded"}
            and _is_active_point(pt)
            and float(pt["x"]) <= 2.0
            and float(pt["y"]) <= 2.0
        ]
        if zero_ids:
            issues.append(
                _issue(
                    "B_POSE_ZERO_VISIBLE",
                    "REVIEW",
                    uid,
                    fname,
                    [p_uid],
                    f"Points {zero_ids} are near (0, 0) while marked visible/occluded; set outside=1 if out of frame.",
                    seat=seat,
                    point_ids=zero_ids,
                )
            )

        # B_POSE_OUT_OF_SCOPE
        if pose_scope(pose.get("points", [])) == "OUT_OF_SCOPE":
            issues.append(
                _issue(
                    "B_POSE_OUT_OF_SCOPE",
                    "REVIEW",
                    uid,
                    fname,
                    [p_uid],
                    f"Skeleton {p_uid} is OUT_OF_SCOPE (lacks head landmark evidence or visible points); verify pose inclusion.",
                    seat=seat,
                )
            )

    # 2. Pose-required image coverage per seat
    images_by_name = {row.get("file_name"): uid for uid, row in images.items() if row.get("file_name")}
    if manifest:
        pose_req_uids = {
            images_by_name[name]
            for name, row in manifest.items()
            if row.get("pose_required") is True and name in images_by_name
        }
    else:
        pose_req_uids = set(poses_by_img.keys())

    for uid in sorted(pose_req_uids):
        fname = images.get(uid, {}).get("file_name", "")
        box_by_seat: dict[str, list[dict]] = defaultdict(list)
        pose_by_seat: dict[str, list[dict]] = defaultdict(list)
        for box in person_boxes_by_img.get(uid, []):
            box_by_seat[box.get("seat") or ""].append(box)
        for pose in poses_by_img.get(uid, []):
            pose_by_seat[pose.get("seat") or ""].append(pose)
        for seat in sorted(set(box_by_seat) | set(pose_by_seat)):
            nb = len(box_by_seat[seat])
            np_ = len(pose_by_seat[seat])
            if np_ < nb:
                issues.append(
                    _issue(
                        "B_POSE_MISSING_PERSON",
                        "REVIEW",
                        uid,
                        fname,
                        [b["annotation_uid"] for b in box_by_seat[seat]],
                        f"Seat {seat!r} has {nb} person box(es) but {np_} skeleton(s); confirm OUT_OF_SCOPE or add pose.",
                        seat=seat,
                    )
                )
            elif np_ > nb:
                issues.append(
                    _issue(
                        "B_POSE_COUNT_MISMATCH",
                        "ERROR",
                        uid,
                        fname,
                        [p["annotation_uid"] for p in pose_by_seat[seat]],
                        f"Seat {seat!r} has {np_} skeleton(s) but only {nb} person box(es) in OMS.",
                        seat=seat,
                    )
                )

    # 3. Seat-band hint, duplicate overlapping boxes, and child-seat hint
    bands = seat_map.get("bands_x_fraction") or {}
    margin = float(seat_map.get("ambiguous_band_half_width", 0.04))

    for box in boxes:
        uid = box["image_uid"]
        fname = images.get(uid, {}).get("file_name", "")
        seat = box.get("seat") or ""
        if box.get("label") in {"person", "child_seat"} and seat in bands and finite_box(box.get("bbox")):
            width = float(images.get(uid, {}).get("width") or 0)
            if width > 0:
                ref_x: float | None = None
                if box["label"] == "person" and box["annotation_uid"] in matched_pose_by_box_uid:
                    ref_x = _hip_midpoint_x(matched_pose_by_box_uid[box["annotation_uid"]][1])
                if ref_x is None:
                    x1, _y1, x2, _y2 = (float(v) for v in box["bbox"])
                    ref_x = 0.5 * (x1 + x2)
                xf = ref_x / width
                alo, ahi = float(bands[seat][0]), float(bands[seat][1])
                if xf < alo - margin or xf > ahi + margin:
                    suggested = None
                    for other, bounds in bands.items():
                        if other == seat:
                            continue
                        olo, ohi = float(bounds[0]), float(bounds[1])
                        if (olo + margin) <= xf <= (ohi - margin):
                            suggested = other
                            break
                    if suggested is not None:
                        issues.append(
                            _issue(
                                "B_SEAT_BAND_HINT",
                                "REVIEW",
                                uid,
                                fname,
                                [box["annotation_uid"]],
                                f"{box['label']} {box['annotation_uid']} has seat={seat}, but horizontal center {xf:.3f} falls in {suggested} band.",
                                seat=seat,
                                suggested_seat=suggested,
                                x_fraction=round(xf, 3),
                            )
                        )

        if box.get("label") == "person" and box.get("age") == "child":
            cseats = [b for b in boxes_by_img.get(uid, []) if b.get("label") == "child_seat"]
            has_match = any(
                (cs.get("seat") and cs.get("seat") == seat)
                or (
                    finite_box(box.get("bbox"))
                    and finite_box(cs.get("bbox"))
                    and iou(box["bbox"], cs["bbox"]) > 0.0
                )
                for cs in cseats
            )
            if not has_match:
                issues.append(
                    _issue(
                        "B_CHILD_NO_SEAT_HINT",
                        "REVIEW",
                        uid,
                        fname,
                        [box["annotation_uid"]],
                        f"Child box {box['annotation_uid']} at seat {seat!r} has no overlapping or same-seat child_seat.",
                        seat=seat,
                    )
                )

    for uid, img_boxes in boxes_by_img.items():
        fname = images.get(uid, {}).get("file_name", "")
        for i in range(len(img_boxes)):
            b1 = img_boxes[i]
            if not finite_box(b1.get("bbox")):
                continue
            for j in range(i + 1, len(img_boxes)):
                b2 = img_boxes[j]
                if b1.get("label") != b2.get("label") or not finite_box(b2.get("bbox")):
                    continue
                if b1.get("label") == "person" and {b1.get("age"), b2.get("age")} == {"adult", "child"}:
                    continue
                overlap = iou(b1["bbox"], b2["bbox"])
                if overlap >= 0.75:
                    issues.append(
                        _issue(
                            "B_DUP_OVERLAP_BOX",
                            "REVIEW",
                            uid,
                            fname,
                            [b1["annotation_uid"], b2["annotation_uid"]],
                            f"Two {b1['label']} boxes overlap strongly (IoU={overlap:.2f}); check for duplicate annotation.",
                            seat=b1.get("seat") or "",
                            iou=round(overlap, 3),
                        )
                    )

    return issues
