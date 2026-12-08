"""Unit and integration tests for the Day 22 OMS Bonus Core toolkit."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from PIL import Image

from oms_lab.normalize import load_manifest_by_name, normalize_xml
from oms_lab.xmlio import write_images_xml
from oms_bonus.__main__ import main as bonus_main
from oms_bonus.cross_qa import check_cross_qa, has_cvat_metadata, load_cvat_bundle
from oms_bonus.iaa import (
    cohen_kappa,
    compare_oms_annotations,
    compare_pose_annotations,
    diff_before_after,
)
from oms_bonus.prelabel_study import run_prelabel_study
from oms_bonus.qc_audit import audit_review_coverage, build_qc4_evidence, load_review_log
from oms_bonus.visualize import (
    ensure_safe_output_dir,
    render_diff_overlays,
    render_qa_overlays,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SEAT_MAP = json.loads((REPO_ROOT / "config/seat_maps/zoe_rear.json").read_text(encoding="utf-8"))
THRESHOLDS = yaml.safe_load((REPO_ROOT / "config/thresholds.yaml").read_text(encoding="utf-8"))


def _make_person_box(
    uid: str = "img-b1",
    image_uid: str = "img1",
    seat: str = "S3",
    age: str = "adult",
    belt: str = "unknown",
    can_review: bool = False,
    occluded: bool = False,
    bbox: list[float] | None = None,
) -> dict:
    return {
        "image_uid": image_uid,
        "annotation_uid": uid,
        "label": "person",
        "bbox": bbox or [80.0, 100.0, 280.0, 560.0],
        "seat": seat,
        "age": age,
        "belt": belt,
        "can_review": can_review,
        "occluded": occluded,
    }


def _make_child_seat_box(
    uid: str = "img-cs1",
    image_uid: str = "img1",
    seat: str = "S3",
    bbox: list[float] | None = None,
) -> dict:
    return {
        "image_uid": image_uid,
        "annotation_uid": uid,
        "label": "child_seat",
        "bbox": bbox or [60.0, 200.0, 300.0, 600.0],
        "seat": seat,
        "occluded": True,
    }


def _make_skeleton(
    uid: str = "img-p1",
    image_uid: str = "img1",
    seat: str = "S3",
    cx: float = 180.0,
    cy: float = 280.0,
    *,
    swap_lr: bool = False,
    zero_pt_ids: set[int] | None = None,
    outside_ids: set[int] | None = None,
    occluded_ids: set[int] | None = None,
) -> dict:
    zero_pt_ids = zero_pt_ids or set()
    outside_ids = outside_ids or set()
    occluded_ids = occluded_ids or set()

    # Even IDs are image-right (cx + dx), odd IDs are image-left (cx - dx)
    offsets = {
        1: (0.0, -140.0),
        2: (15.0, -150.0),
        3: (-15.0, -150.0),
        4: (30.0, -145.0),
        5: (-30.0, -145.0),
        6: (50.0, -80.0),
        7: (-50.0, -80.0),
        8: (60.0, -10.0),
        9: (-60.0, -10.0),
        10: (55.0, 50.0),
        11: (-55.0, 50.0),
        12: (35.0, 40.0),
        13: (-35.0, 40.0),
        14: (40.0, 140.0),
        15: (-40.0, 140.0),
        16: (42.0, 230.0),
        17: (-42.0, 230.0),
    }

    points = []
    for pid in range(1, 18):
        dx, dy = offsets[pid]
        if swap_lr and pid != 1:
            dx = -dx
        if pid in outside_ids:
            state = "outside"
            x, y = None, None
        elif pid in zero_pt_ids:
            state = "occluded" if pid in occluded_ids else "visible"
            x, y = 0.0, 0.0
        else:
            state = "occluded" if pid in occluded_ids else "visible"
            x, y = cx + dx, cy + dy
        points.append({"id": pid, "state": state, "x": x, "y": y})

    return {
        "image_uid": image_uid,
        "annotation_uid": uid,
        "label": "person",
        "seat": seat,
        "points": points,
    }


def _to_xml_payload(
    file_name: str,
    width: int = 960,
    height: int = 640,
    boxes: list[dict] | None = None,
    poses: list[dict] | None = None,
) -> dict:
    xml_boxes = []
    for b in boxes or []:
        attrs = {"seat": b["seat"]}
        if b["label"] == "person":
            attrs.update(
                {
                    "age": b["age"],
                    "belt": b["belt"],
                    "can_review": "true" if b.get("can_review") else "false",
                }
            )
        xml_boxes.append(
            {
                "label": b["label"],
                "bbox": b["bbox"],
                "occluded": bool(b.get("occluded", False)),
                "attributes": attrs,
            }
        )
    xml_poses = []
    for p in poses or []:
        xml_poses.append(
            {
                "label": p.get("label", "person"),
                "attributes": {"seat": p["seat"]},
                "points": p["points"],
            }
        )
    return {
        "name": file_name,
        "width": width,
        "height": height,
        "boxes": xml_boxes,
        "poses": xml_poses,
    }


# ---------------------------------------------------------------------------
# Core 1: cross_qa tests
# ---------------------------------------------------------------------------


def test_cross_qa_pose_box_mismatch_catches_wrong_seat_when_both_seats_occupied():
    images = {"img1": {"image_uid": "img1", "file_name": "w01.jpg", "width": 960, "height": 640}}
    boxes = [
        _make_person_box(uid="b-s3", seat="S3", bbox=[60, 100, 300, 580]),
        _make_person_box(uid="b-s5", seat="S5", bbox=[660, 100, 900, 580]),
    ]
    # Skeleton drawn on S5 person (cx=780), but annotator forgot to change seat from default S3
    bad_pose = _make_skeleton(uid="p-bad", seat="S3", cx=780.0, cy=280.0)
    good_pose = _make_skeleton(uid="p-ok", seat="S3", cx=180.0, cy=280.0)

    issues_bad = check_cross_qa(images, boxes, [bad_pose], SEAT_MAP, THRESHOLDS)
    mismatch = [i for i in issues_bad if i["rule_id"] == "B_POSE_BOX_MISMATCH"]
    assert len(mismatch) == 1
    assert mismatch[0]["severity"] == "ERROR"
    assert mismatch[0]["suggested_seat"] == "S5"

    issues_good = check_cross_qa(images, boxes, [good_pose], SEAT_MAP, THRESHOLDS)
    assert not [i for i in issues_good if i["rule_id"] == "B_POSE_BOX_MISMATCH"]


def test_cross_qa_lr_swap_and_zero_visible():
    images = {"img1": {"image_uid": "img1", "file_name": "w01.jpg", "width": 960, "height": 640}}
    boxes = [_make_person_box(seat="S3", bbox=[60, 100, 300, 580])]

    normal_pose = _make_skeleton(seat="S3", cx=180.0, cy=280.0, zero_pt_ids=set(), outside_ids={16, 17})
    assert not [i for i in check_cross_qa(images, boxes, [normal_pose], SEAT_MAP, THRESHOLDS) if i["rule_id"] in {"B_POSE_LR_SWAP", "B_POSE_ZERO_VISIBLE"}]

    swapped_pose = _make_skeleton(seat="S3", cx=180.0, cy=280.0, swap_lr=True, zero_pt_ids={17})
    issues = check_cross_qa(images, boxes, [swapped_pose], SEAT_MAP, THRESHOLDS)
    rule_ids = {i["rule_id"] for i in issues}
    assert "B_POSE_LR_SWAP" in rule_ids
    assert "B_POSE_ZERO_VISIBLE" in rule_ids
    zero_issue = next(i for i in issues if i["rule_id"] == "B_POSE_ZERO_VISIBLE")
    assert zero_issue["point_ids"] == [17]


def test_cross_qa_seat_band_hint_respects_ambiguous_margin():
    images = {"img1": {"image_uid": "img1", "file_name": "w02.jpg", "width": 1000, "height": 640}}
    # Clearly inside S5 band [0.65, 1.0] with margin 0.04 => cx/W = 0.80 >= 0.69
    wrong_seat_box = _make_person_box(uid="b-wrong", seat="S3", bbox=[700, 100, 900, 580])
    issues = check_cross_qa(images, [wrong_seat_box], [], SEAT_MAP, THRESHOLDS)
    band_hints = [i for i in issues if i["rule_id"] == "B_SEAT_BAND_HINT"]
    assert len(band_hints) == 1
    assert band_hints[0]["suggested_seat"] == "S5"

    # Inside ambiguous band near S3/S4 boundary (cx/W = 0.36 -> within 0.35 + 0.04) => no hint
    border_box = _make_person_box(uid="b-border", seat="S3", bbox=[260, 100, 460, 580])
    assert not [i for i in check_cross_qa(images, [border_box], [], SEAT_MAP, THRESHOLDS) if i["rule_id"] == "B_SEAT_BAND_HINT"]


def test_cross_qa_dup_overlap_and_adult_holding_child_exception():
    images = {"img1": {"image_uid": "img1", "file_name": "w03.jpg", "width": 960, "height": 640}}
    dup_adults = [
        _make_person_box(uid="a1", seat="S3", age="adult", bbox=[100, 100, 300, 500]),
        _make_person_box(uid="a2", seat="S3", age="adult", bbox=[105, 105, 295, 495]),
    ]
    issues = check_cross_qa(images, dup_adults, [], SEAT_MAP, THRESHOLDS)
    assert any(i["rule_id"] == "B_DUP_OVERLAP_BOX" for i in issues)

    adult_holding_child = [
        _make_person_box(uid="a1", seat="S3", age="adult", bbox=[100, 100, 300, 500]),
        _make_person_box(uid="c1", seat="S3", age="child", can_review=True, bbox=[105, 105, 295, 495]),
        _make_child_seat_box(uid="cs1", seat="S3", bbox=[90, 200, 310, 560]),
    ]
    issues_exc = check_cross_qa(images, adult_holding_child, [], SEAT_MAP, THRESHOLDS)
    assert not any(i["rule_id"] == "B_DUP_OVERLAP_BOX" for i in issues_exc)
    assert not any(i["rule_id"] == "B_CHILD_NO_SEAT_HINT" for i in issues_exc)


def test_cross_qa_pose_missing_count_child_no_seat_out_of_scope_and_metadata(tmp_path):
    images = {"img1": {"image_uid": "img1", "file_name": "w01.jpg", "width": 960, "height": 640}}
    manifest = {"w01.jpg": {"image_uid": "img1", "file_name": "w01.jpg", "pose_required": True}}

    # Child at S3 with no child_seat, plus adult at S5 with 0 skeletons -> missing person pose & child_no_seat
    boxes = [
        _make_person_box(uid="c1", seat="S3", age="child", can_review=True, bbox=[100, 200, 260, 520]),
        _make_person_box(uid="a1", seat="S5", age="adult", bbox=[680, 100, 880, 580]),
    ]
    # Out-of-scope skeleton (head points 1..5 all outside) and duplicate count at S3 (2 poses vs 1 box)
    p_oos = _make_skeleton(uid="p1", seat="S3", cx=180.0, cy=280.0, outside_ids={1, 2, 3, 4, 5})
    p_extra = _make_skeleton(uid="p2", seat="S3", cx=180.0, cy=280.0)

    xml_with_meta = tmp_path / "oms.xml"
    xml_with_meta.write_text(
        '<?xml version="1.0" encoding="utf-8"?><annotations><meta><task/></meta>'
        '<image id="0" name="w01.jpg" width="960" height="640"/></annotations>',
        encoding="utf-8",
    )
    assert has_cvat_metadata(xml_with_meta) is True

    issues = check_cross_qa(
        images,
        boxes,
        [p_oos, p_extra],
        SEAT_MAP,
        THRESHOLDS,
        manifest=manifest,
        meta_files=["oms.xml"],
    )
    rids = {i["rule_id"] for i in issues}
    assert "B_CVAT_METADATA_PRESENT" in rids
    assert "B_CHILD_NO_SEAT_HINT" in rids
    assert "B_POSE_OUT_OF_SCOPE" in rids
    assert "B_POSE_MISSING_PERSON" in rids
    assert "B_POSE_COUNT_MISMATCH" in rids


# ---------------------------------------------------------------------------
# Core 2: iaa tests
# ---------------------------------------------------------------------------


def test_cohen_kappa_handles_partial_and_degenerate_cases():
    assert cohen_kappa([]) is None
    assert cohen_kappa([("S3", "S3"), ("S3", "S3")]) == 1.0
    assert cohen_kappa([("S3", "S5"), ("S3", "S5")]) == 0.0
    k = cohen_kappa([("S3", "S3"), ("S3", "S3"), ("S5", "S5"), ("S3", "S5")])
    assert k is not None and 0.0 < k < 1.0


def test_oms_iaa_metrics_and_critical_child_severity(tmp_path):
    a1_xml = tmp_path / "a1.xml"
    a2_xml = tmp_path / "a2.xml"
    write_images_xml(
        [
            _to_xml_payload(
                "w08.jpg",
                boxes=[
                    _make_person_box(seat="S3", age="child", can_review=True, bbox=[100, 150, 260, 500]),
                    _make_person_box(seat="S5", age="adult", belt="fastened", bbox=[680, 100, 880, 580]),
                ],
            )
        ],
        a1_xml,
    )
    write_images_xml(
        [
            _to_xml_payload(
                "w08.jpg",
                boxes=[
                    _make_person_box(seat="S3", age="adult", can_review=False, bbox=[100, 150, 260, 500]),
                    _make_person_box(seat="S5", age="adult", belt="unknown", bbox=[680, 100, 880, 580]),
                ],
            )
        ],
        a2_xml,
    )
    res = compare_oms_annotations(
        normalize_xml(a1_xml),
        normalize_xml(a2_xml),
        THRESHOLDS,
    )
    assert res["summary"]["box_f1"] == 1.0
    assert res["summary"]["mean_iou"] == 1.0
    assert res["attributes"]["seat"]["kappa"] == 1.0
    assert res["attributes"]["age"]["agreement"] == 0.5
    assert res["severity_counts"]["CRITICAL"] >= 1
    assert any(d["kind"] == "age_mismatch" and d["severity"] == "CRITICAL" for d in res["disagreements"])
    assert any(d["kind"] == "belt_mismatch" and d["severity"] == "MINOR" for d in res["disagreements"])


def test_pose_iaa_detects_inter_annotator_lr_swap(tmp_path):
    p1_xml = tmp_path / "p1.xml"
    p2_xml = tmp_path / "p2.xml"
    sk_normal = _make_skeleton(seat="S3", cx=200.0, cy=300.0, swap_lr=False)
    sk_swapped = _make_skeleton(seat="S3", cx=200.0, cy=300.0, swap_lr=True)
    write_images_xml([_to_xml_payload("w08.jpg", poses=[sk_normal])], p1_xml)
    write_images_xml([_to_xml_payload("w08.jpg", poses=[sk_swapped])], p2_xml)

    res = compare_pose_annotations(normalize_xml(p1_xml), normalize_xml(p2_xml), THRESHOLDS)
    assert res["summary"]["n_matched"] == 1
    assert res["summary"]["state_agreement"] == 1.0
    assert res["summary"]["vis_pck"] == pytest.approx(1 / 17, abs=1e-3)
    assert res["summary"]["lr_swap_suspected_count"] == 1
    assert res["severity_counts"]["CRITICAL"] == 1
    assert res["disagreements"][0]["kind"] == "pose_lr_swap_between_annotators"


def test_diff_before_after_counts_transitions(tmp_path):
    b_xml = tmp_path / "before.xml"
    a_xml = tmp_path / "after.xml"
    write_images_xml(
        [_to_xml_payload("w01.jpg", boxes=[_make_person_box(seat="S1", belt="fastened")])],
        b_xml,
    )
    write_images_xml(
        [
            _to_xml_payload(
                "w01.jpg",
                boxes=[
                    _make_person_box(seat="S3", belt="unknown"),
                    _make_child_seat_box(seat="S3"),
                ],
            )
        ],
        a_xml,
    )
    diff = diff_before_after(normalize_xml(b_xml), normalize_xml(a_xml), THRESHOLDS)
    assert diff["added_total"] == 1
    assert diff["added_by_label"] == {"child_seat": 1}
    assert diff["attr_transitions"]["seat:S1->S3"] == 1
    assert diff["attr_transitions"]["belt:fastened->unknown"] == 1


# ---------------------------------------------------------------------------
# Core 3: qc_audit tests
# ---------------------------------------------------------------------------


def test_qc_audit_coverage_and_qc4_evidence(tmp_path):
    log_path = tmp_path / "review_log.csv"
    log_path.write_text(
        "image,issue,status,reason,reviewer\n"
        "w01.jpg,R_BELT_OCC checked,confirmed,Verified strap obscured,ReviewerE\n"
        "w03.jpg,Pending check,open,Needs second view,ReviewerE\n",
        encoding="utf-8",
    )
    rows = load_review_log(log_path)
    assert len(rows) == 2

    starter_issues = [
        {"rule_id": "R_BELT_OCC", "severity": "REVIEW", "image_uid": "i1", "file_name": "w01.jpg", "annotation_uids": ["b1"], "description": "belt"},
        {"rule_id": "R_CHILD_REVIEW_FLAG", "severity": "REVIEW", "image_uid": "i2", "file_name": "w02.jpg", "annotation_uids": ["b2"], "description": "child"},
    ]
    cov = audit_review_coverage(starter_issues, [], rows)
    assert cov["documented_images"] == ["w01.jpg"]
    assert cov["undocumented_images"] == ["w02.jpg"]
    assert cov["image_coverage_rate"] == 0.5
    assert cov["n_open_log_rows"] == 1
    assert cov["open_log_rows"][0]["image"] == "w03.jpg"

    images = {
        "i1": {"image_uid": "i1", "file_name": "w01.jpg", "width": 960, "height": 640},
        "i2": {"image_uid": "i2", "file_name": "w02.jpg", "width": 960, "height": 640},
    }
    boxes = [
        _make_person_box(uid="b1", image_uid="i1", seat="S3", belt="fastened", occluded=True),
        _make_person_box(uid="b2", image_uid="i2", seat="S5", age="child", can_review=False),
    ]
    qc4 = build_qc4_evidence(images, boxes, [], starter_issues, [])
    assert len(qc4) == 8
    assert all(entry["manual_verification_required"] is True for entry in qc4)
    assert all("answer" not in entry for entry in qc4)
    assert "w02.jpg" in qc4[3]["flagged_files"]


# ---------------------------------------------------------------------------
# Core 4: prelabel_study tests
# ---------------------------------------------------------------------------


def test_prelabel_study_on_real_demo_checkpoints():
    manifest = load_manifest_by_name(REPO_ROOT / "data/manifests/images.jsonl")
    d2 = normalize_xml(REPO_ROOT / "demo/checkpoints/D2_with_errors.xml", manifest)
    d3 = normalize_xml(REPO_ROOT / "demo/checkpoints/D3_corrected.xml", manifest)

    report = run_prelabel_study(d2, d2, d3, SEAT_MAP, THRESHOLDS, manifest=manifest)
    corr = report["corrections_from_noisy"]
    assert corr["seat_layout_fixed"] == 1
    assert corr["belt_corrected"] == 1
    assert corr["missing_object_added"]["total"] == 2
    assert corr["missing_object_added"]["child_added"] == 1

    prog = report["error_progression"]["noisy_subset"]
    assert prog["noisy"]["n_error"] == 1
    assert prog["after"]["n_error"] == 0
    # Empty d22_d06.jpg should not trigger B_PRELABEL_UNCHANGED, while untouched non-empty d22_d03/d04 do
    assert "d22_d06.jpg" not in report["unchanged_noisy_images"]
    assert "d22_d03.jpg" in report["unchanged_noisy_images"]


def test_prelabel_study_flags_unchanged_nonempty_noisy_image(tmp_path):
    noisy_xml = tmp_path / "noisy.xml"
    after_xml = tmp_path / "after.xml"
    payload = [
        _to_xml_payload("w11.jpg", boxes=[_make_person_box(seat="S3", belt="unknown")]),
        _to_xml_payload("w12.jpg", boxes=[]),
    ]
    write_images_xml(payload, noisy_xml)
    write_images_xml(payload, after_xml)

    report = run_prelabel_study(
        normalize_xml(noisy_xml),
        normalize_xml(noisy_xml),
        normalize_xml(after_xml),
        SEAT_MAP,
        THRESHOLDS,
    )
    assert report["unchanged_noisy_images"] == ["w11.jpg"]
    assert [w["rule_id"] for w in report["warnings"]] == ["B_PRELABEL_UNCHANGED"]


# ---------------------------------------------------------------------------
# Core 5: visualize & safety boundary tests
# ---------------------------------------------------------------------------


def test_visualize_safety_guard_blocks_tracked_dirs():
    with pytest.raises(ValueError):
        ensure_safe_output_dir(REPO_ROOT / "src" / "overlays", REPO_ROOT)
    with pytest.raises(ValueError):
        ensure_safe_output_dir(REPO_ROOT / "report" / "overlays", REPO_ROOT)
    safe = ensure_safe_output_dir(REPO_ROOT / "reports" / "bonus" / "overlays", REPO_ROOT)
    assert safe == (REPO_ROOT / "reports" / "bonus" / "overlays").resolve()


def test_visualize_renders_qa_and_diff_overlays(tmp_path):
    manifest = load_manifest_by_name(REPO_ROOT / "data/manifests/images.jsonl")
    d3 = normalize_xml(REPO_ROOT / "demo/checkpoints/D3_corrected.xml", manifest)
    d2 = normalize_xml(REPO_ROOT / "demo/checkpoints/D2_with_errors.xml", manifest)

    # Filter to d22_d02.jpg and attach a 17-point skeleton
    d02_img = next(row for row in d3["images"] if row["file_name"] == "d22_d02.jpg")
    uid = d02_img["image_uid"]
    d02_boxes = [b for b in d3["boxes"] if b["image_uid"] == uid]
    pose_payload = {
        "images": [d02_img],
        "boxes": [],
        "poses": [_make_skeleton(uid=f"{uid}-p1", image_uid=uid, seat="S5", cx=720.0, cy=320.0, occluded_ids={14, 15})],
    }
    oms_payload = {"images": [d02_img], "boxes": d02_boxes, "poses": []}

    qa_out = tmp_path / "qa"
    rendered = render_qa_overlays(
        oms_payload,
        pose_payload,
        REPO_ROOT / "data/images",
        qa_out,
        SEAT_MAP,
        repo_root=REPO_ROOT,
    )
    assert len(rendered) == 1
    assert rendered[0].is_file()
    with Image.open(rendered[0]) as im:
        assert im.size == (960, 640)

    diff_out = tmp_path / "diff"
    diff_rendered = render_diff_overlays(
        {"images": [d02_img], "boxes": [b for b in d2["boxes"] if b["image_uid"] == uid], "poses": []},
        oms_payload,
        REPO_ROOT / "data/images",
        diff_out,
        repo_root=REPO_ROOT,
    )
    assert len(diff_rendered) == 1
    assert diff_rendered[0].is_file()


# ---------------------------------------------------------------------------
# CLI integration tests
# ---------------------------------------------------------------------------


def test_cli_audit_iaa_prelabel_and_render(tmp_path):
    manifest_path = str(REPO_ROOT / "data/manifests/images.jsonl")
    config_path = str(REPO_ROOT / "config/lab.yaml")
    d2_path = str(REPO_ROOT / "demo/checkpoints/D2_with_errors.xml")
    d3_path = str(REPO_ROOT / "demo/checkpoints/D3_corrected.xml")

    # 1. prelabel-study
    study_out = tmp_path / "study"
    assert bonus_main([
        "prelabel-study", "--noisy", d2_path, "--before", d2_path, "--after", d3_path,
        "--manifest", manifest_path, "--config", config_path, "--out", str(study_out),
    ]) == 0
    assert (study_out / "prelabel_study.json").is_file()
    assert (study_out / "prelabel_study.md").is_file()

    # 2. iaa (oms and pose)
    iaa_out = tmp_path / "iaa"
    assert bonus_main([
        "iaa", "--a1", d2_path, "--a2", d3_path, "--mode", "oms",
        "--manifest", manifest_path, "--config", config_path, "--out", str(iaa_out),
    ]) == 0
    assert (iaa_out / "iaa.json").is_file()
    assert (iaa_out / "iaa.md").is_file()

    pose_a1 = tmp_path / "pose_a1.xml"
    pose_a2 = tmp_path / "pose_a2.xml"
    write_images_xml([_to_xml_payload("d22_d02.jpg", poses=[_make_skeleton(seat="S5", cx=720.0, cy=320.0)])], pose_a1)
    write_images_xml([_to_xml_payload("d22_d02.jpg", poses=[_make_skeleton(seat="S5", cx=721.0, cy=320.0)])], pose_a2)
    pose_iaa_out = tmp_path / "pose_iaa"
    assert bonus_main([
        "iaa", "--a1", str(pose_a1), "--a2", str(pose_a2), "--mode", "pose",
        "--manifest", manifest_path, "--config", config_path, "--out", str(pose_iaa_out),
    ]) == 0
    assert (pose_iaa_out / "iaa.json").is_file()
    assert json.loads((pose_iaa_out / "iaa.json").read_text(encoding="utf-8"))["summary"]["vis_pck"] == 1.0

    # 3. audit (clean D3 succeeds, D2 with --fail-on-errors exits 5)
    audit_ok = tmp_path / "audit_ok"
    assert bonus_main([
        "audit", "--oms", d3_path, "--manifest", manifest_path,
        "--config", config_path, "--out", str(audit_ok), "--fail-on-errors",
    ]) == 0
    assert (audit_ok / "audit.json").is_file()
    assert (audit_ok / "audit.md").is_file()

    audit_err = tmp_path / "audit_err"
    assert bonus_main([
        "audit", "--oms", d2_path, "--manifest", manifest_path,
        "--config", config_path, "--out", str(audit_err), "--fail-on-errors",
    ]) == 5

    # 4. render (QA and diff) outside repo (tmp_path) succeeds, while inside tracked src/ fails with code 2
    render_ok = tmp_path / "overlays"
    assert bonus_main([
        "render", "--oms", d3_path, "--manifest", manifest_path,
        "--images", str(REPO_ROOT / "data/images"), "--config", config_path, "--out", str(render_ok),
    ]) == 0
    assert len(list(render_ok.glob("*.png"))) == 6

    diff_ok = tmp_path / "diff_overlays"
    assert bonus_main([
        "render", "--oms", d2_path, "--compare-oms", d3_path, "--manifest", manifest_path,
        "--images", str(REPO_ROOT / "data/images"), "--config", config_path, "--out", str(diff_ok),
    ]) == 0
    assert len(list(diff_ok.glob("*_diff.png"))) == 6

    assert bonus_main([
        "render", "--oms", d3_path, "--manifest", manifest_path,
        "--images", str(REPO_ROOT / "data/images"), "--config", config_path,
        "--out", str(REPO_ROOT / "src/forbidden_overlays"),
    ]) == 2
