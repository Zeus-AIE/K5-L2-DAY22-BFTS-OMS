"""JSON and Markdown report renderers for the Day 22 OMS bonus toolkit."""

from __future__ import annotations

import json
from pathlib import Path


def write_json(data: dict, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def render_audit_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# OMS Bonus Cross-QA & QC4 Audit",
        "",
        "## Summary",
        "",
        f"- Images: `{s['n_images']}`, Boxes: `{s['n_boxes']}`, Poses: `{s['n_poses']}`",
        f"- Starter checks: `ERROR={s['n_starter_error']}`, `REVIEW={s['n_starter_review']}`",
        f"- Bonus cross-QA: `ERROR={s['n_bonus_error']}`, `REVIEW={s['n_bonus_review']}`",
        f"- Total: `ERROR={s['total_error']}`, `REVIEW={s['total_review']}`",
        "",
    ]

    all_issues = [*report["starter_issues"], *report["bonus_issues"]]
    lines.extend(["## Findings", ""])
    if not all_issues:
        lines.append("No structural or cross-QA issues detected.")
    else:
        lines.append("| Severity | Rule | File | Seat | IDs | Description |")
        lines.append("|---|---|---|---|---|---|")
        for row in all_issues:
            ids = ", ".join(row.get("annotation_uids") or []) or "-"
            lines.append(
                f"| {row['severity']} | `{row['rule_id']}` | {row.get('file_name') or '-'} | "
                f"{row.get('seat') or '-'} | `{ids}` | {row['description']} |"
            )
    lines.append("")

    cov = report.get("review_coverage")
    if cov is not None:
        lines.extend(
            [
                "## Review Log Coverage",
                "",
                f"- Flagged images: `{cov['n_flagged_images']}` | Documented: `{cov['n_documented_images']}` "
                f"| Undocumented: `{cov['n_undocumented_images']}` | Coverage: `{cov['image_coverage_rate']:.1%}`",
                f"- Total log rows: `{cov['n_review_log_rows']}` | Open rows: `{cov['n_open_log_rows']}`",
            ]
        )
        if cov["undocumented_images"]:
            lines.append(f"- Missing in `review_log.csv`: {', '.join(cov['undocumented_images'])}")
        lines.append("")

    lines.extend(["## QC4 Evidence Summary (Manual Verification Required)", ""])
    lines.append("| Item | Question | Flagged Files | Issues |")
    lines.append("|---:|---|---|---|")
    for item in report["qc4_evidence"]:
        files = ", ".join(item["flagged_files"]) or "none"
        icounts = ", ".join(f"{k}:{v}" for k, v in item["issue_counts"].items()) or "none"
        lines.append(f"| {item['item']} | {item['question']} | {files} | {icounts} |")
    lines.append("")
    return "\n".join(lines)


def render_iaa_markdown(report: dict) -> str:
    s = report["summary"]
    labels = report["labels"]
    lines = [
        f"# Double-Annotation Agreement ({report['mode'].upper()}): {labels['a1']} vs {labels['a2']}",
        "",
        "## Summary",
        "",
    ]
    if report["mode"] == "oms":
        lines.extend(
            [
                f"- Images: `{s['n_images']}` | `{labels['a1']}` boxes: `{s['n_a1']}` | "
                f"`{labels['a2']}` boxes: `{s['n_a2']}` | Matched: `{s['n_matched']}`",
                f"- Box F1: `{s['box_f1']}` | Mean IoU: `{s['mean_iou']}` | Min IoU: `{s['min_iou']}` | "
                f"IoU pass rate: `{s['iou_pass_rate']}` (`n={s['iou_support']}`)",
                "",
                "## Attribute Agreement",
                "",
                "| Attribute | Agreement | Cohen's κ | Support | Mismatches |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for attr, info in report["attributes"].items():
            lines.append(
                f"| `{attr}` | {info['agreement']} | {info['kappa']} | {info['support']} | {info['mismatches']} |"
            )
    else:
        lines.extend(
            [
                f"- Images: `{s['n_images']}` | `{labels['a1']}` poses: `{s['n_a1']}` | "
                f"`{labels['a2']}` poses: `{s['n_a2']}` | Matched: `{s['n_matched']}`",
                f"- State agreement: `{s['state_agreement']}` | Visible PCK@5px: `{s['vis_pck']}` | "
                f"Occluded PCK@20px: `{s['occ_pck']}` | Mean L2: `{s['mean_l2_px']} px`",
                f"- Suspected LR swaps between annotators: `{s['lr_swap_suspected_count']}`",
            ]
        )
    lines.append("")

    sev = report["severity_counts"]
    lines.extend(
        [
            f"## Disagreements (CRITICAL={sev['CRITICAL']}, MAJOR={sev['MAJOR']}, MINOR={sev['MINOR']})",
            "",
        ]
    )
    if not report["disagreements"]:
        lines.append("No disagreements found.")
    else:
        lines.append("| Severity | File | Kind | A1 | A2 |")
        lines.append("|---|---|---|---|---|")
        for row in report["disagreements"]:
            lines.append(
                f"| {row['severity']} | {row['file_name']} | `{row['kind']}` | "
                f"{row.get('a1_value')} | {row.get('a2_value')} |"
            )
    lines.append("")
    return "\n".join(lines)


def render_prelabel_study_markdown(report: dict) -> str:
    ep = report["error_progression"]["noisy_subset"]
    corr = report["corrections_from_noisy"]
    lines = [
        "# Prelabel Noise & Correction Study",
        "",
        f"- Noisy prelabel subset: `{report['n_noisy_images']}` images | From-scratch subset: `{report['n_scratch_images']}` images",
        "",
        "## Checker Progression on Prelabel Subset",
        "",
        "| Stage | Boxes | ERROR | REVIEW |",
        "|---|---:|---:|---:|",
    ]
    for stage in ("noisy", "before", "after"):
        row = ep[stage]
        lines.append(f"| `{stage}` | {row['n_boxes']} | {row['n_error']} | {row['n_review']} |")
    lines.extend(
        [
            "",
            "## Corrections Measured (`noisy` -> `after`)",
            "",
            "| Correction Type | Count |",
            "|---|---:|",
            f"| Seat layout errors fixed (`S1`/`S2` -> observable) | {corr['seat_layout_fixed']} |",
            f"| Other seat reassignments | {corr['seat_reassigned']} |",
            f"| Class label corrections | {corr['label_corrected']} |",
            f"| Age corrections | {corr['age_corrected']} |",
            f"| Belt corrections | {corr['belt_corrected']} |",
            f"| `can_review` flag updates | {corr['can_review_corrected']} |",
            f"| `occluded` flag updates | {corr['occluded_corrected']} |",
            f"| BBoxes adjusted (`IoU < 0.995`) | {corr['bbox_adjusted']} |",
            f"| BBoxes shifted below IoU pass bar | {corr['bbox_below_pass_bar']} |",
            f"| Missing objects added (`child_added={corr['missing_object_added']['child_added']}`) | {corr['missing_object_added']['total']} |",
            f"| Spurious boxes removed | {corr['spurious_box_removed']['total']} |",
            "",
        ]
    )
    if report["unchanged_noisy_images"]:
        lines.append(
            f"**Warning (`B_PRELABEL_UNCHANGED`)**: Unchanged non-empty prelabel images: {', '.join(report['unchanged_noisy_images'])}"
        )
        lines.append("")

    eff = report["review_effort_comparison"]
    lines.extend(
        [
            "## Review Effort (`before` -> `after`)",
            "",
            f"- Prelabeled subset: `{eff['prelabeled_subset']['n_changed_images']}/{eff['prelabeled_subset']['n_images']}` images modified "
            f"(+{eff['prelabeled_subset']['added_total']} / -{eff['prelabeled_subset']['removed_total']} / moved={eff['prelabeled_subset']['moved_total']})",
        ]
    )
    if eff["from_scratch_subset"] is not None:
        fs = eff["from_scratch_subset"]
        lines.append(
            f"- From-scratch subset: `{fs['n_changed_images']}/{fs['n_images']}` images modified "
            f"(+{fs['added_total']} / -{fs['removed_total']} / moved={fs['moved_total']})"
        )
    lines.extend(["", "## Study Limitations", ""])
    for item in report["limitations"]:
        lines.append(f"- {item}")
    lines.append("")
    return "\n".join(lines)
