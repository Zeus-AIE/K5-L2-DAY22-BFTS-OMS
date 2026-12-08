"""Local-only Pillow overlay rendering for OMS QA and double-annotation diff."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from oms_lab.schema import finite_box

DEFAULT_POSE_EDGES = (
    (1, 2), (1, 3), (2, 4), (3, 5),
    (6, 7), (6, 8), (8, 10), (7, 9), (9, 11),
    (6, 12), (7, 13), (12, 13),
    (12, 14), (14, 16), (13, 15), (15, 17),
)

LABEL_COLORS = {
    "person": (52, 133, 251),
    "child_seat": (174, 118, 252),
    "item": (240, 154, 50),
}
ISSUE_BOX_COLOR = (235, 64, 52)
A1_DIFF_COLOR = (0, 210, 255)
A2_DIFF_COLOR = (255, 110, 40)


def ensure_safe_output_dir(out_dir: Path, repo_root: Path) -> Path:
    """Allow output outside the repo or inside gitignored reports/ and work/ only."""
    resolved_out = Path(out_dir).resolve()
    resolved_root = Path(repo_root).resolve()
    if resolved_out.is_relative_to(resolved_root):
        allowed_roots = (resolved_root / "reports", resolved_root / "work")
        if not any(resolved_out.is_relative_to(allowed) for allowed in allowed_roots):
            raise ValueError(
                f"Refusing to write image overlays inside tracked directory {out_dir}. "
                "Write to reports/ or a directory outside the repository."
            )
    return resolved_out


def _load_pose_edges(repo_root: Path) -> list[tuple[int, int]]:
    schema_path = repo_root / "config" / "schema" / "pose17_v1.json"
    if schema_path.is_file():
        data = json.loads(schema_path.read_text(encoding="utf-8"))
        return [(int(a), int(b)) for a, b in data.get("edges", DEFAULT_POSE_EDGES)]
    return list(DEFAULT_POSE_EDGES)


def _draw_dashed_line(
    draw: ImageDraw.ImageDraw,
    p1: tuple[float, float],
    p2: tuple[float, float],
    *,
    fill: tuple[int, int, int],
    width: int = 2,
    dash_len: float = 8.0,
    gap_len: float = 6.0,
) -> None:
    x1, y1 = p1
    x2, y2 = p2
    dist = math.hypot(x2 - x1, y2 - y1)
    if dist <= 1e-6:
        return
    ux, uy = (x2 - x1) / dist, (y2 - y1) / dist
    pos = 0.0
    while pos < dist:
        end = min(dist, pos + dash_len)
        draw.line(
            [(x1 + ux * pos, y1 + uy * pos), (x1 + ux * end, y1 + uy * end)],
            fill=fill,
            width=width,
        )
        pos += dash_len + gap_len


def _draw_tag(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    bg_color: tuple[int, int, int],
    font: ImageFont.ImageFont,
    img_w: int,
    img_h: int,
) -> None:
    x, y = xy
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pad = 2
    tx = max(0.0, min(x, max(0.0, img_w - tw - 2 * pad - 1)))
    ty = max(24.0, min(y, max(24.0, img_h - th - 2 * pad - 1)))
    draw.rectangle([tx, ty, tx + tw + 2 * pad, ty + th + 2 * pad], fill=bg_color)
    draw.text((tx + pad, ty + pad), text, fill=(255, 255, 255), font=font)


def _group_by_file(payload: dict) -> tuple[list[str], dict[str, list[dict]], dict[str, list[dict]]]:
    uid_to_name = {row["image_uid"]: row["file_name"] for row in payload.get("images", []) if row.get("file_name")}
    names = list(uid_to_name.values())
    boxes_by_file: dict[str, list[dict]] = defaultdict(list)
    poses_by_file: dict[str, list[dict]] = defaultdict(list)
    for box in payload.get("boxes", []):
        fname = uid_to_name.get(box.get("image_uid", ""), box.get("image_uid", ""))
        boxes_by_file[fname].append(box)
        if fname not in names:
            names.append(fname)
    for pose in payload.get("poses", []):
        fname = uid_to_name.get(pose.get("image_uid", ""), pose.get("image_uid", ""))
        poses_by_file[fname].append(pose)
        if fname not in names:
            names.append(fname)
    return sorted(set(names)), boxes_by_file, poses_by_file


def render_qa_overlays(
    oms_payload: dict,
    pose_payload: dict | None,
    images_dir: Path,
    out_dir: Path,
    seat_map: dict,
    *,
    issues: list[dict] | None = None,
    repo_root: Path | None = None,
) -> list[Path]:
    """Render QA overlays with seat bands, OMS boxes, and Pose 17 skeletons."""
    effective_root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]
    safe_out = ensure_safe_output_dir(out_dir, effective_root)
    safe_out.mkdir(parents=True, exist_ok=True)

    edges = _load_pose_edges(effective_root)
    font = ImageFont.load_default()

    oms_names, boxes_by_file, oms_poses_by_file = _group_by_file(oms_payload)
    pose_names: list[str] = []
    pose_only_by_file: dict[str, list[dict]] = defaultdict(list)
    if pose_payload is not None:
        pose_names, _, pose_only_by_file = _group_by_file(pose_payload)

    all_names = sorted(set(oms_names) | set(pose_names))
    flagged_uids: set[str] = set()
    issue_counts: dict[str, tuple[int, int]] = {}
    err_counter: dict[str, int] = defaultdict(int)
    rev_counter: dict[str, int] = defaultdict(int)
    for row in issues or []:
        sev = row.get("severity")
        fname = row.get("file_name") or ""
        if sev in {"ERROR", "REVIEW"}:
            for uid in row.get("annotation_uids") or []:
                flagged_uids.add(uid)
            if fname:
                if sev == "ERROR":
                    err_counter[fname] += 1
                else:
                    rev_counter[fname] += 1
    for fname in all_names:
        issue_counts[fname] = (err_counter[fname], rev_counter[fname])

    rendered: list[Path] = []
    bands = seat_map.get("bands_x_fraction") or {}

    for fname in all_names:
        img_path = Path(images_dir) / fname
        if not img_path.is_file():
            raise FileNotFoundError(img_path)
        with Image.open(img_path) as src_img:
            canvas = src_img.convert("RGB")
        draw = ImageDraw.Draw(canvas)
        w, h = canvas.size

        # Seat-band guide lines
        for seat_name, bounds in bands.items():
            lo, hi = float(bounds[0]), float(bounds[1])
            cx = 0.5 * (lo + hi) * w
            draw.text((max(4, cx - 10), h - 18), seat_name, fill=(220, 220, 220), font=font)
            if 0.0 < lo < 1.0:
                _draw_dashed_line(draw, (lo * w, 24), (lo * w, h), fill=(180, 180, 180), width=1, dash_len=6, gap_len=6)

        img_boxes = boxes_by_file.get(fname, [])
        for box in img_boxes:
            if not finite_box(box.get("bbox")):
                continue
            x1, y1, x2, y2 = (float(v) for v in box["bbox"])
            flagged = box.get("annotation_uid") in flagged_uids
            color = ISSUE_BOX_COLOR if flagged else LABEL_COLORS.get(box.get("label", ""), (200, 200, 200))
            draw.rectangle([x1, y1, x2, y2], outline=color, width=4 if flagged else 2)

            uid_short = str(box.get("annotation_uid", "")).split("-")[-1]
            lbl = box.get("label", "?")
            seat = box.get("seat") or "?"
            if lbl == "person":
                tag = f"{uid_short}|{seat}|{box.get('age') or '?'}|{box.get('belt') or '?'}|rev={box.get('can_review')}"
            else:
                tag = f"{uid_short}|{lbl}|{seat}"
            if box.get("occluded"):
                tag += "|occ"
            _draw_tag(draw, (x1, y1 - 15), tag, color, font, w, h)

        img_poses = [*oms_poses_by_file.get(fname, []), *pose_only_by_file.get(fname, [])]
        for pose in img_poses:
            pts = {pt.get("id"): pt for pt in pose.get("points", []) if pt.get("id") is not None}
            for u, v in edges:
                pu, pv = pts.get(u), pts.get(v)
                if not pu or not pv:
                    continue
                if pu.get("state") == "outside" or pv.get("state") == "outside":
                    continue
                if pu.get("x") is None or pv.get("x") is None:
                    continue
                p1 = (float(pu["x"]), float(pu["y"]))
                p2 = (float(pv["x"]), float(pv["y"]))
                if pu.get("state") == "occluded" or pv.get("state") == "occluded":
                    _draw_dashed_line(draw, p1, p2, fill=(230, 230, 120), width=2, dash_len=5, gap_len=4)
                else:
                    draw.line([p1, p2], fill=(220, 255, 220), width=2)

            for pid, pt in sorted(pts.items()):
                state = pt.get("state")
                if state == "outside" or pt.get("x") is None:
                    continue
                px, py = float(pt["x"]), float(pt["y"])
                if pid == 1:
                    pt_color = (255, 225, 0)
                elif pid % 2 == 0:
                    pt_color = (0, 230, 255)  # even = image-right
                else:
                    pt_color = (255, 80, 150)  # odd = image-left
                r = 4
                if state == "occluded":
                    draw.ellipse([px - r, py - r, px + r, py + r], outline=pt_color, width=2)
                else:
                    draw.ellipse([px - r, py - r, px + r, py + r], fill=pt_color, outline=(20, 20, 20), width=1)
                draw.text((px + 5, py - 6), str(pid), fill=pt_color, font=font)

            # Label skeleton seat near first active head/shoulder point
            anchor = next(
                (pts[k] for k in (1, 6, 7, 12, 13) if k in pts and pts[k].get("state") != "outside" and pts[k].get("x") is not None),
                None,
            )
            if anchor is not None:
                p_uid = str(pose.get("annotation_uid", "")).split("-")[-1]
                _draw_tag(
                    draw,
                    (float(anchor["x"]) - 10, float(anchor["y"]) - 20),
                    f"pose:{p_uid}|seat={pose.get('seat') or '?'}",
                    (0, 140, 140),
                    font,
                    w,
                    h,
                )

        n_err, n_rev = issue_counts[fname]
        draw.rectangle([0, 0, w, 22], fill=(20, 24, 30))
        banner = (
            f"{fname} | boxes={len(img_boxes)} poses={len(img_poses)} | "
            f"ERR={n_err} REV={n_rev} | Even=ImgRight(Cyan) Odd=ImgLeft(Pink)"
        )
        draw.text((6, 5), banner, fill=(245, 245, 245), font=font)

        dest = safe_out / f"{Path(fname).stem}_qa.png"
        canvas.save(dest, format="PNG")
        rendered.append(dest)

    return rendered


def render_diff_overlays(
    a1_payload: dict,
    a2_payload: dict,
    images_dir: Path,
    out_dir: Path,
    *,
    label_a1: str = "A1",
    label_a2: str = "A2",
    repo_root: Path | None = None,
) -> list[Path]:
    """Render side-by-side color-coded box overlays comparing two annotation sets."""
    effective_root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]
    safe_out = ensure_safe_output_dir(out_dir, effective_root)
    safe_out.mkdir(parents=True, exist_ok=True)
    font = ImageFont.load_default()

    names1, boxes1, _ = _group_by_file(a1_payload)
    names2, boxes2, _ = _group_by_file(a2_payload)
    all_names = sorted(set(names1) | set(names2))
    rendered: list[Path] = []

    for fname in all_names:
        img_path = Path(images_dir) / fname
        if not img_path.is_file():
            raise FileNotFoundError(img_path)
        with Image.open(img_path) as src_img:
            canvas = src_img.convert("RGB")
        draw = ImageDraw.Draw(canvas)
        w, h = canvas.size

        b1_list = boxes1.get(fname, [])
        b2_list = boxes2.get(fname, [])
        for box in b1_list:
            if not finite_box(box.get("bbox")):
                continue
            x1, y1, x2, y2 = (float(v) for v in box["bbox"])
            draw.rectangle([x1, y1, x2, y2], outline=A1_DIFF_COLOR, width=3)
            _draw_tag(
                draw,
                (x1, y1 - 15),
                f"{label_a1}:{box.get('label')}|{box.get('seat')}",
                (0, 130, 170),
                font,
                w,
                h,
            )

        for box in b2_list:
            if not finite_box(box.get("bbox")):
                continue
            x1, y1, x2, y2 = (float(v) for v in box["bbox"])
            draw.rectangle([x1 + 2, y1 + 2, x2 - 2, y2 - 2], outline=A2_DIFF_COLOR, width=2)
            _draw_tag(
                draw,
                (x1, y2 + 2),
                f"{label_a2}:{box.get('label')}|{box.get('seat')}",
                (190, 75, 20),
                font,
                w,
                h,
            )

        draw.rectangle([0, 0, w, 22], fill=(20, 24, 30))
        draw.text(
            (6, 5),
            f"{fname} | {label_a1}(Cyan)={len(b1_list)} vs {label_a2}(Orange)={len(b2_list)}",
            fill=(245, 245, 245),
            font=font,
        )

        dest = safe_out / f"{Path(fname).stem}_diff.png"
        canvas.save(dest, format="PNG")
        rendered.append(dest)

    return rendered
