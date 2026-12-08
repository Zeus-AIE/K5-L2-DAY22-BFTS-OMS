"""CLI router for the Day 22 OMS bonus toolkit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from xml.etree.ElementTree import ParseError

import yaml
from defusedxml.common import DefusedXmlException

from oms_lab.normalize import load_manifest_by_name, normalize_xml
from oms_lab.qc import check_boxes, check_poses
from oms_lab.schema import load_json
from oms_bonus.cross_qa import check_cross_qa, load_cvat_bundle
from oms_bonus.iaa import compare_oms_annotations, compare_pose_annotations
from oms_bonus.prelabel_study import run_prelabel_study
from oms_bonus.qc_audit import audit_review_coverage, build_qc4_evidence, load_review_log
from oms_bonus.reporting import (
    render_audit_markdown,
    render_iaa_markdown,
    render_prelabel_study_markdown,
    write_json,
)
from oms_bonus.visualize import render_diff_overlays, render_qa_overlays


def _load_lab_config(config_path: str) -> dict:
    cfg_path = Path(config_path)
    if not cfg_path.is_file():
        raise FileNotFoundError(cfg_path)
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    lab_root = cfg_path.resolve().parent.parent if cfg_path.parent.name == "config" else cfg_path.resolve().parent
    cfg["_root"] = lab_root
    cfg["_thresholds"] = yaml.safe_load((lab_root / cfg["thresholds"]).read_text(encoding="utf-8"))
    cfg["_seat_map"] = load_json(lab_root / cfg["seat_map"])
    return cfg


def _load_manifest_optional(manifest_arg: str) -> dict[str, dict]:
    if not manifest_arg:
        return {}
    path = Path(manifest_arg)
    if not path.is_file():
        raise FileNotFoundError(path)
    return load_manifest_by_name(path)


def cmd_audit(args: argparse.Namespace) -> int:
    cfg = _load_lab_config(args.config)
    bundle = load_cvat_bundle(
        Path(args.oms),
        Path(args.pose) if args.pose else None,
        Path(args.manifest) if args.manifest else None,
    )
    images = bundle["images_by_uid"]
    starter_issues = check_boxes(bundle["boxes"], images, cfg["_seat_map"], cfg["_thresholds"]) + check_poses(
        bundle["poses"], images
    )
    for row in starter_issues:
        row["file_name"] = images.get(row["image_uid"], {}).get("file_name", "")

    bonus_issues = check_cross_qa(
        images,
        bundle["boxes"],
        bundle["poses"],
        cfg["_seat_map"],
        cfg["_thresholds"],
        manifest=bundle["manifest"],
        meta_files=bundle["meta_files"],
    )

    iaa_disagreements = None
    if args.iaa_json:
        iaa_path = Path(args.iaa_json)
        if not iaa_path.is_file():
            raise FileNotFoundError(iaa_path)
        iaa_data = json.loads(iaa_path.read_text(encoding="utf-8"))
        iaa_disagreements = iaa_data.get("disagreements") or []

    review_coverage = None
    if args.review_log:
        log_rows = load_review_log(Path(args.review_log))
        review_coverage = audit_review_coverage(starter_issues, bonus_issues, log_rows, iaa_disagreements)

    qc4_evidence = build_qc4_evidence(
        images,
        bundle["boxes"],
        bundle["poses"],
        starter_issues,
        bonus_issues,
        manifest=bundle["manifest"],
        meta_files=bundle["meta_files"],
    )

    n_starter_err = sum(1 for r in starter_issues if r["severity"] == "ERROR")
    n_starter_rev = sum(1 for r in starter_issues if r["severity"] == "REVIEW")
    n_bonus_err = sum(1 for r in bonus_issues if r["severity"] == "ERROR")
    n_bonus_rev = sum(1 for r in bonus_issues if r["severity"] == "REVIEW")

    report = {
        "summary": {
            "n_images": len(images),
            "n_boxes": len(bundle["boxes"]),
            "n_poses": len(bundle["poses"]),
            "n_starter_error": n_starter_err,
            "n_starter_review": n_starter_rev,
            "n_bonus_error": n_bonus_err,
            "n_bonus_review": n_bonus_rev,
            "total_error": n_starter_err + n_bonus_err,
            "total_review": n_starter_rev + n_bonus_rev,
        },
        "starter_issues": starter_issues,
        "bonus_issues": bonus_issues,
        "review_coverage": review_coverage,
        "qc4_evidence": qc4_evidence,
    }

    out_dir = Path(args.out)
    write_json(report, out_dir / "audit.json")
    (out_dir / "audit.md").write_text(render_audit_markdown(report), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False))
    if args.fail_on_errors and report["summary"]["total_error"] > 0:
        return 5
    return 0


def cmd_iaa(args: argparse.Namespace) -> int:
    cfg = _load_lab_config(args.config)
    manifest = _load_manifest_optional(args.manifest)
    p1, p2 = Path(args.a1), Path(args.a2)
    for p in (p1, p2):
        if not p.is_file():
            raise FileNotFoundError(p)
    a1_payload = normalize_xml(p1, manifest, reject_metadata=False)
    a2_payload = normalize_xml(p2, manifest, reject_metadata=False)
    only_images = {item.strip() for item in args.images.split(",") if item.strip()} if args.images else None

    if args.mode == "oms":
        report = compare_oms_annotations(a1_payload, a2_payload, cfg["_thresholds"], only_images=only_images)
    else:
        report = compare_pose_annotations(a1_payload, a2_payload, cfg["_thresholds"], only_images=only_images)

    out_dir = Path(args.out)
    write_json(report, out_dir / "iaa.json")
    (out_dir / "iaa.md").write_text(render_iaa_markdown(report), encoding="utf-8")
    print(json.dumps({"mode": args.mode, **report["summary"], "severity_counts": report["severity_counts"]}, ensure_ascii=False))
    return 0


def cmd_prelabel_study(args: argparse.Namespace) -> int:
    cfg = _load_lab_config(args.config)
    manifest = _load_manifest_optional(args.manifest)
    noisy_p, before_p, after_p = Path(args.noisy), Path(args.before), Path(args.after)
    for p in (noisy_p, before_p, after_p):
        if not p.is_file():
            raise FileNotFoundError(p)

    noisy_payload = normalize_xml(noisy_p, manifest, reject_metadata=False)
    before_payload = normalize_xml(before_p, manifest, reject_metadata=False)
    after_payload = normalize_xml(after_p, manifest, reject_metadata=False)

    report = run_prelabel_study(
        noisy_payload,
        before_payload,
        after_payload,
        cfg["_seat_map"],
        cfg["_thresholds"],
        manifest=manifest,
    )
    out_dir = Path(args.out)
    write_json(report, out_dir / "prelabel_study.json")
    (out_dir / "prelabel_study.md").write_text(render_prelabel_study_markdown(report), encoding="utf-8")
    print(
        json.dumps(
            {
                "n_noisy_images": report["n_noisy_images"],
                "n_scratch_images": report["n_scratch_images"],
                "unchanged_noisy_images": report["unchanged_noisy_images"],
                "corrections_from_noisy": report["corrections_from_noisy"],
            },
            ensure_ascii=False,
        )
    )
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    cfg = _load_lab_config(args.config)
    manifest = _load_manifest_optional(args.manifest)
    images_dir = Path(args.images)
    if not images_dir.is_dir():
        raise FileNotFoundError(images_dir)

    if args.compare_oms:
        oms_p, cmp_p = Path(args.oms), Path(args.compare_oms)
        for p in (oms_p, cmp_p):
            if not p.is_file():
                raise FileNotFoundError(p)
        a1 = normalize_xml(oms_p, manifest, reject_metadata=False)
        a2 = normalize_xml(cmp_p, manifest, reject_metadata=False)
        rendered = render_diff_overlays(
            a1,
            a2,
            images_dir,
            Path(args.out),
            label_a1=oms_p.stem,
            label_a2=cmp_p.stem,
            repo_root=cfg["_root"],
        )
    else:
        bundle = load_cvat_bundle(
            Path(args.oms),
            Path(args.pose) if args.pose else None,
            Path(args.manifest) if args.manifest else None,
        )
        images = bundle["images_by_uid"]
        starter = check_boxes(bundle["boxes"], images, cfg["_seat_map"], cfg["_thresholds"]) + check_poses(
            bundle["poses"], images
        )
        for row in starter:
            row["file_name"] = images.get(row["image_uid"], {}).get("file_name", "")
        bonus = check_cross_qa(
            images,
            bundle["boxes"],
            bundle["poses"],
            cfg["_seat_map"],
            cfg["_thresholds"],
            manifest=bundle["manifest"],
            meta_files=bundle["meta_files"],
        )
        rendered = render_qa_overlays(
            {"images": bundle["images"], "boxes": bundle["boxes"], "poses": []},
            {"images": bundle["images"], "boxes": [], "poses": bundle["poses"]} if bundle["poses"] else None,
            images_dir,
            Path(args.out),
            cfg["_seat_map"],
            issues=[*starter, *bonus],
            repo_root=cfg["_root"],
        )
    print(json.dumps({"rendered_count": len(rendered), "out_dir": str(args.out)}, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="oms_bonus")
    sub = parser.add_subparsers(dest="cmd", required=True)

    aud = sub.add_parser("audit", help="Run cross-task QA, review-log coverage, and QC4 evidence summary")
    aud.add_argument("--oms", required=True)
    aud.add_argument("--pose", default=None)
    aud.add_argument("--manifest", default="")
    aud.add_argument("--config", default="config/lab.yaml")
    aud.add_argument("--review-log", default=None)
    aud.add_argument("--iaa-json", default=None)
    aud.add_argument("--out", required=True)
    aud.add_argument("--fail-on-errors", action="store_true")
    aud.set_defaults(func=cmd_audit)

    iaa_cmd = sub.add_parser("iaa", help="Measure double-annotation agreement on OMS or Pose XMLs")
    iaa_cmd.add_argument("--a1", required=True)
    iaa_cmd.add_argument("--a2", required=True)
    iaa_cmd.add_argument("--mode", choices=("oms", "pose"), required=True)
    iaa_cmd.add_argument("--manifest", default="")
    iaa_cmd.add_argument("--config", default="config/lab.yaml")
    iaa_cmd.add_argument("--images", default="")
    iaa_cmd.add_argument("--out", required=True)
    iaa_cmd.set_defaults(func=cmd_iaa)

    pre = sub.add_parser("prelabel-study", help="Quantify corrections from noisy prelabels -> before -> after")
    pre.add_argument("--noisy", required=True)
    pre.add_argument("--before", required=True)
    pre.add_argument("--after", required=True)
    pre.add_argument("--manifest", default="")
    pre.add_argument("--config", default="config/lab.yaml")
    pre.add_argument("--out", required=True)
    pre.set_defaults(func=cmd_prelabel_study)

    ren = sub.add_parser("render", help="Render QA or diff image overlays into a gitignored directory")
    ren.add_argument("--oms", required=True)
    ren.add_argument("--pose", default=None)
    ren.add_argument("--compare-oms", default=None)
    ren.add_argument("--manifest", default="")
    ren.add_argument("--images", required=True)
    ren.add_argument("--config", default="config/lab.yaml")
    ren.add_argument("--out", required=True)
    ren.set_defaults(func=cmd_render)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except SystemExit:
        raise
    except FileNotFoundError as exc:
        print(f"missing input: {exc}", file=sys.stderr)
        return 3
    except (ValueError, KeyError, ParseError, DefusedXmlException, yaml.YAMLError) as exc:
        print(f"invalid input: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
