#!/usr/bin/env python3
"""Build a self-contained HTML qualification report from results.json.

Usage:
    python build_report.py <results.json> [--output report.html] [--previous <old results.json>]
                           [--max-image-kb 1500]

The report has no JavaScript and no external resource; every value is escaped and a CSP
restricts the page to its own stylesheet and embedded images. Exit codes: 0 report written,
2 invalid input. Standard library only.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

STATUSES = ("pass", "fail", "not_implemented", "skipped", "blocked")
SEVERITIES = ("critical", "high", "medium", "low", "info")
FAILING = {"fail", "not_implemented"}
NOT_RUN = {"skipped", "blocked"}
SERIOUS = {"critical", "high"}
MEASURE_STATUSES = {"verified", "contradicted", "not_verified"}
GAP_KINDS = {"missing", "stub", "claimed", "contradicted", "dead-config", "undocumented"}
TASK_TYPES = {"fix", "rework", "feature"}
IMAGE_TYPES = {
    ".png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    ".jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".gif": ("image/gif", (b"GIF87a", b"GIF89a")),
    ".webp": ("image/webp", (b"RIFF",)),
}
LINKED_TYPES = {".txt", ".log", ".json", ".xml", ".sarif", ".csv", ".html"}
TOTAL_IMAGE_BUDGET = 40 * 1024 * 1024
SECRET_PATTERNS = (
    re.compile(r"(?i)(authorization:\s*(?:bearer|basic)\s+)([^\s\"']{0,4})[^\s\"']*"),
    re.compile(
        r"(?i)((?:__host-)?session|csrf[_-]?token|api[_-]?key|(?:access|refresh|id)[_-]?token"
        r"|client[_-]?secret|password|passwd|secret)(\"?\s*[=:]\s*\"?)([^\s;&\",]{0,4})[^\s;&\",]*"
    ),
)
LABELS = {
    "pass": "Pass", "fail": "Fail", "not_implemented": "Not implemented", "skipped": "Skipped",
    "blocked": "Blocked", "partial": "Partial", "not_tested": "Not tested", "verified": "Verified",
    "contradicted": "Contradicted", "not_verified": "Not verified", "qualified": "Qualified",
    "qualified_with_reservations": "Qualified with reservations", "not_qualified": "Not qualified",
}


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def mask(text: object) -> str:
    out = "" if text is None else str(text)
    for pattern in SECRET_PATTERNS:
        out = pattern.sub(lambda m: "".join(m.groups()) + "…", out)
    return out


def badge(kind: str, text: str | None = None) -> str:
    return f'<span class="badge c-{esc(kind)}">{esc(text or LABELS.get(kind, kind))}</span>'


# --- validation -----------------------------------------------------------------------------

def _need(obj: dict, key: str, kind: type, where: str, errors: list[str]) -> None:
    if not isinstance(obj.get(key), kind) or obj.get(key) in ("", []):
        errors.append(f"{where}: '{key}' is required ({kind.__name__})")


def _check_enum(obj: dict, key: str, allowed: set | tuple, where: str, errors: list[str]) -> None:
    if key in obj and obj[key] not in allowed:
        errors.append(f"{where}: '{key}' must be one of {sorted(allowed)}, got {obj[key]!r}")


def _validate_check(check: object, where: str, errors: list[str]) -> None:
    if not isinstance(check, dict):
        errors.append(f"{where}: must be an object")
        return
    _need(check, "id", str, where, errors)
    _need(check, "title", str, where, errors)
    if check.get("status") not in STATUSES:
        errors.append(f"{where}: 'status' must be one of {list(STATUSES)}")
    _check_enum(check, "severity", SEVERITIES, where, errors)
    if check.get("status") in FAILING and "severity" not in check:
        errors.append(f"{where}: 'severity' is required for a {check.get('status')} check")
    if check.get("status") in NOT_RUN and not check.get("reason"):
        errors.append(f"{where}: 'reason' is required for a {check.get('status')} check")
    for i, art in enumerate(check.get("artifacts") or []):
        if not isinstance(art, dict) or not isinstance(art.get("path"), str):
            errors.append(f"{where}.artifacts[{i}]: needs a 'path' string")


def _validate_lists(data: dict, errors: list[str]) -> None:
    rules = (
        ("features", None, None),
        ("measures", "status", MEASURE_STATUSES),
        ("implementation_gaps", "kind", GAP_KINDS),
        ("tasks", "type", TASK_TYPES),
    )
    for key, enum_key, allowed in rules:
        items = data.get(key, [])
        if not isinstance(items, list):
            errors.append(f"'{key}' must be a list")
            continue
        for i, item in enumerate(items):
            where = f"{key}[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{where}: must be an object")
                continue
            _need(item, "id", str, where, errors)
            _need(item, "title", str, where, errors)
            if enum_key:
                _check_enum(item, enum_key, allowed, where, errors)
            _check_enum(item, "severity", SEVERITIES, where, errors)


def validate(data: object) -> list[str]:
    if not isinstance(data, dict):
        return ["top level must be an object"]
    errors: list[str] = []
    if data.get("schema_version") != 1:
        errors.append("'schema_version' must be 1")
    for key in ("project", "run", "scope"):
        if not isinstance(data.get(key), dict):
            errors.append(f"'{key}' is required (object)")
    if isinstance(data.get("project"), dict):
        _need(data["project"], "name", str, "project", errors)
    if isinstance(data.get("run"), dict):
        _need(data["run"], "id", str, "run", errors)
    categories = data.get("categories")
    if not isinstance(categories, list):
        errors.append("'categories' is required (list)")
        categories = []
    for ci, cat in enumerate(categories):
        if not isinstance(cat, dict) or not isinstance(cat.get("checks"), list):
            errors.append(f"categories[{ci}]: needs 'id', 'title' and a 'checks' list")
            continue
        _need(cat, "id", str, f"categories[{ci}]", errors)
        _need(cat, "title", str, f"categories[{ci}]", errors)
        for ki, check in enumerate(cat["checks"]):
            _validate_check(check, f"categories[{ci}].checks[{ki}]", errors)
    _validate_lists(data, errors)
    for fi, feat in enumerate(data.get("features") or []):
        criteria = feat.get("criteria", []) if isinstance(feat, dict) else []
        if not isinstance(criteria, list):
            errors.append(f"features[{fi}].criteria must be a list")
            continue
        for ci, crit in enumerate(criteria):
            where = f"features[{fi}].criteria[{ci}]"
            if not isinstance(crit, dict):
                errors.append(f"{where}: must be an object")
                continue
            _need(crit, "id", str, where, errors)
            _need(crit, "title", str, where, errors)
    return errors[:50]


# --- analysis -------------------------------------------------------------------------------

def all_checks(data: dict) -> list[dict]:
    return [check for cat in data["categories"] for check in cat["checks"]]


def _features_of(check: dict) -> list[str]:
    value = check.get("feature")
    if isinstance(value, list):
        return [str(v) for v in value]
    return [str(value)] if value else []


def coverage(feature: dict, checks: list[dict]) -> tuple[int, int, int]:
    """Return (criteria, tested, passed) for a feature; a criterion is tested when one of its checks ran."""
    criteria = feature.get("criteria") or []
    tested = passed = 0
    for crit in criteria:
        own = [c["status"] for c in checks if c.get("criterion") == crit["id"]]
        if any(s not in NOT_RUN for s in own):
            tested += 1
        if own and all(s == "pass" for s in own):
            passed += 1
    return len(criteria), tested, passed


def feature_status(feature_id: str, checks: list[dict]) -> str:
    statuses = [c["status"] for c in checks if feature_id in _features_of(c)]
    ran = [s for s in statuses if s not in NOT_RUN]
    if not ran:
        return "not_tested"
    if all(s == "not_implemented" for s in ran):
        return "not_implemented"
    if any(s in FAILING for s in ran):
        return "partial" if "pass" in ran else "fail"
    return "pass"


def verdict(data: dict, checks: list[dict]) -> tuple[str, list[str]]:
    blocking: list[str] = []
    reserved: list[str] = []
    serious = [c for c in checks if c["status"] in FAILING and c.get("severity") in SERIOUS]
    if serious:
        blocking.append(f"{len(serious)} critical or high finding(s): " + ", ".join(c["id"] for c in serious[:8]))
    for m in data.get("measures", []):
        if m.get("status") == "contradicted":
            blocking.append(f"Declared measure contradicted: {m['id']} {m['title']}")
        elif m.get("status") == "not_verified":
            reserved.append(f"Declared measure not verified: {m['id']} {m['title']}")
    for f in data.get("features", []):
        status = feature_status(f["id"], checks)
        if f.get("claimed") == "done" and status in {"fail", "not_implemented"}:
            blocking.append(f"Feature marked done does not work: {f['id']} {f['title']}")
        elif status == "not_tested":
            reserved.append(f"Feature not tested: {f['id']} {f['title']}")
        else:
            total, tested, _ = coverage(f, checks)
            if f.get("claimed") == "done" and tested < total:
                reserved.append(f"Feature marked done has untested criteria: {f['id']} ({tested}/{total} tested)")
    other = [c for c in checks if c["status"] in FAILING and c.get("severity") not in SERIOUS | {"info"}]
    if other:
        reserved.append(f"{len(other)} other finding(s)")
    unrun = [c for c in checks if c["status"] in NOT_RUN and c.get("severity") in SERIOUS]
    if unrun:
        reserved.append(f"{len(unrun)} critical or high check(s) not run: " + ", ".join(c["id"] for c in unrun[:8]))
    if not any(c["status"] not in NOT_RUN for c in checks):
        reserved.append("No check ran")
    if blocking:
        return "not_qualified", blocking + reserved
    return ("qualified_with_reservations", reserved) if reserved else ("qualified", [])


def changes_since(previous: dict, checks: list[dict]) -> list[tuple[str, str, str, str]]:
    old = {c["id"]: c["status"] for c in all_checks(previous)}
    new = {c["id"]: c for c in checks}
    rows = []
    for cid in sorted(set(old) | set(new)):
        before, now = old.get(cid, "new"), new[cid]["status"] if cid in new else "absent"
        if before != now:
            rows.append((cid, new[cid]["title"] if cid in new else "", before, now))
    return rows


# --- artifacts ------------------------------------------------------------------------------

class Artifacts:
    """Resolves artifact paths inside the run folder and embeds or links them."""

    def __init__(self, run_dir: Path, report_dir: Path, max_image_bytes: int) -> None:
        self.run_dir = run_dir.resolve()
        self.report_dir = report_dir.resolve()
        self.max_image_bytes = max_image_bytes
        self.budget = TOTAL_IMAGE_BUDGET

    def _resolve(self, rel: str) -> Path | None:
        path = (self.run_dir / rel).resolve()
        if not path.is_relative_to(self.run_dir) or not path.is_file():
            return None
        return path

    def _link(self, path: Path, label: str) -> str:
        href = quote(Path(os.path.relpath(path, self.report_dir)).as_posix(), safe="/")
        return f'<a href="{esc(href)}">{esc(label)}</a>'

    def _data_uri(self, path: Path) -> str | None:
        mime, magics = IMAGE_TYPES[path.suffix.lower()]
        size = path.stat().st_size
        if size > self.max_image_bytes or size > self.budget:
            return None
        raw = path.read_bytes()
        if not raw.startswith(magics) or (mime == "image/webp" and raw[8:12] != b"WEBP"):
            return None
        self.budget -= size
        return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"

    def render(self, artifact: dict, embed: bool) -> str:
        rel, label = artifact["path"], artifact.get("label") or artifact["path"]
        path = self._resolve(rel)
        if path is None:
            return f'<p class="muted">Artifact not found in the run folder: {esc(rel)}</p>'
        suffix = path.suffix.lower()
        if embed and suffix in IMAGE_TYPES:
            uri = self._data_uri(path)
            if uri:
                return f'<figure><img src="{esc(uri)}" alt="{esc(label)}"><figcaption>{esc(label)}</figcaption></figure>'
        if suffix in IMAGE_TYPES or suffix in LINKED_TYPES:
            return f"<p>{self._link(path, label)}</p>"
        return f'<p class="muted">{esc(label)} (file type not linked)</p>'


# --- rendering ------------------------------------------------------------------------------

def dynamic_css(counts: Counter, sev_counts: Counter) -> str:
    total = sum(counts.values()) or 1
    stops, start = [], 0.0
    for status in STATUSES:
        share = 100 * counts[status] / total
        if share:
            stops.append(f"var(--{status}) {start:.2f}% {start + share:.2f}%")
            start += share
    gradient = ", ".join(stops) or "var(--border) 0 100%"
    rules = [f".donut {{ background: conic-gradient({gradient}); }}"]
    top = max(sev_counts.values(), default=0) or 1
    rules += [f".w-{s} {{ width: {100 * sev_counts[s] / top:.1f}%; }}" for s in SEVERITIES]
    return "\n".join(rules) + "\n"


def render_header(data: dict, result: str, reasons: list[str]) -> str:
    project, run = data["project"], data["run"]
    meta = [
        ("Run", run.get("id")), ("Version", project.get("version")), ("Commit", project.get("commit")),
        ("Branch", project.get("branch")), ("ASVS", run.get("asvs_level")),
        ("Sensitivity", run.get("sensitivity_level")), ("Started", run.get("started")),
        ("Finished", run.get("finished")), ("Intrusive", "yes" if run.get("intrusive") else "no"),
    ]
    items = "".join(f"<span>{esc(k)}: <strong>{esc(v)}</strong></span>" for k, v in meta if v not in (None, ""))
    reason_list = "".join(f"<li>{esc(r)}</li>" for r in reasons)
    return (
        f'<header class="report c-{result}"><div><p class="muted">Qualification report</p>'
        f"<h1>{esc(project['name'])}</h1><div class=\"meta\">{items}</div></div>"
        f'<div class="verdict"><div class="label">Verdict</div><div class="value">{esc(LABELS[result])}</div></div>'
        + (f'<ul class="reasons">{reason_list}</ul>' if reasons else "")
        + "</header>"
    )


def render_overview(counts: Counter, sev_counts: Counter) -> str:
    ran = sum(counts[s] for s in STATUSES if s not in NOT_RUN)
    rate = f"{round(100 * counts['pass'] / ran)}%" if ran else "n/a"
    cards = [("Checks", sum(counts.values()), "")] + [(LABELS[s], counts[s], f"c-{s}") for s in STATUSES]
    card_html = "".join(f'<div class="card {cls}"><div class="num">{n}</div><div class="lbl">{esc(lbl)}</div></div>' for lbl, n, cls in cards)
    legend = "".join(f'<li class="c-{s}"><i></i>{esc(LABELS[s])}: {counts[s]}</li>' for s in STATUSES)
    bars = "".join(
        f'<div class="row"><span>{esc(s.capitalize())}</span><div class="bar"><span class="fill c-{s} w-{s}"></span></div>'
        f"<strong>{sev_counts[s]}</strong></div>"
        for s in SEVERITIES
    )
    return (
        f'<section class="cards">{card_html}</section><section class="overview">'
        f'<div class="card donut-wrap"><div class="donut"><span>{rate}<small>passed</small></span></div>'
        f'<ul class="legend">{legend}</ul></div>'
        f'<div class="card"><h3>Findings by severity</h3><p class="muted">Failed and not implemented checks</p>'
        f'<div class="bars">{bars}</div></div></section>'
    )


def table(headers: list[str], rows: list[list[str]], empty: str) -> str:
    if not rows:
        return f'<p class="empty">{esc(empty)}</p>'
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(row) + "</tr>" for row in rows)
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def render_features(data: dict, checks: list[dict]) -> str:
    rows = []
    for f in data.get("features", []):
        related = [c["id"] for c in checks if f["id"] in _features_of(c)]
        total, tested, passed = coverage(f, checks)
        criteria = f"{tested}/{total} tested, {passed} passed" if total else "no criteria listed"
        rows.append([
            f'<td class="id">{esc(f["id"])}</td>', f"<td>{esc(f['title'])}</td>",
            f"<td>{esc(f.get('priority', ''))}</td>", f"<td>{esc(f.get('claimed', ''))}</td>",
            f"<td>{badge(feature_status(f['id'], checks))}</td>", f"<td>{esc(criteria)}</td>",
            f'<td class="detail">{esc(", ".join(related))}</td>',
        ])
    return table(["ID", "Feature", "Priority", "Progress file", "Verified", "Criteria", "Checks"], rows, "No feature listed.")


def render_measures(data: dict) -> str:
    rows = [[
        f'<td class="id">{esc(m["id"])}</td>', f"<td>{esc(m['title'])}</td>", f"<td>{esc(m.get('source', ''))}</td>",
        f"<td>{badge(m.get('status', 'not_verified'))}</td>",
        f'<td class="detail">{esc(", ".join(m.get("checks", [])))} {esc(m.get("note", ""))}</td>',
    ] for m in data.get("measures", [])]
    return table(["ID", "Measure", "Declared in", "Status", "Checks and notes"], rows, "No declared measure listed.")


def render_finding(check: dict, artifacts: Artifacts) -> str:
    sev = check.get("severity", "info")
    tags = [badge(sev, sev.capitalize()), badge(check["status"])]
    if check.get("confidence") == "suspected":
        tags.append(badge("skipped", "Suspected"))
    feats = ", ".join(_features_of(check))
    fields = [("Feature", feats), ("ASVS", check.get("asvs")), ("Steps", check.get("steps")),
              ("Expected", check.get("expected")), ("Actual", mask(check.get("actual")))]
    dl = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in fields if v)
    evidence = f'<pre class="evidence">{esc(mask(check["evidence"]))}</pre>' if check.get("evidence") else ""
    arts = "".join(artifacts.render(a, embed=True) for a in check.get("artifacts") or [])
    return (
        f'<article class="finding c-{esc(sev)}"><header><code>{esc(check["id"])}</code>'
        f"<strong>{esc(check['title'])}</strong>{''.join(tags)}</header><dl>{dl}</dl>{evidence}{arts}</article>"
    )


def render_findings(checks: list[dict], artifacts: Artifacts) -> str:
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    failing = sorted((c for c in checks if c["status"] in FAILING), key=lambda c: (rank[c.get("severity", "info")], c["id"]))
    if not failing:
        return '<p class="empty">No failed or missing check.</p>'
    return "".join(render_finding(c, artifacts) for c in failing)


def render_gaps(data: dict) -> str:
    rows = [[
        f'<td class="id">{esc(g["id"])}</td>', f"<td>{badge('not_implemented', g.get('kind', ''))}</td>",
        f"<td>{esc(g['title'])}</td>", f"<td>{esc(g.get('feature', ''))}</td>",
        f'<td class="detail"><code>{esc(g.get("location", ""))}</code> {esc(mask(g.get("evidence", "")))}</td>',
        f"<td>{esc(g.get('confidence', 'confirmed'))}</td>",
    ] for g in data.get("implementation_gaps", [])]
    return table(["ID", "Kind", "Gap", "Feature", "Location and evidence", "Confidence"], rows, "No implementation gap found.")


def render_tasks(data: dict) -> str:
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    tasks = sorted(data.get("tasks", []), key=lambda t: rank.get(t.get("severity", "info"), 9))
    rows = [[
        f'<td class="id">{esc(t["id"])}</td>', f"<td>{esc(t.get('type', ''))}</td>",
        f"<td>{badge(t.get('severity', 'info'), t.get('severity', 'info').capitalize())}</td>",
        f"<td>{esc(t['title'])}</td>", f"<td>{esc(t.get('feature', ''))}</td>",
        f'<td class="detail">{esc(", ".join(t.get("checks", [])))}<br>{esc(t.get("suggestion", ""))}</td>',
    ] for t in tasks]
    return table(["ID", "Type", "Severity", "Task", "Feature", "Checks and suggestion"], rows, "No task proposed.")


def render_category(cat: dict, artifacts: Artifacts) -> str:
    counts = Counter(c["status"] for c in cat["checks"])
    summary = "".join(badge(s, f"{LABELS[s]} {counts[s]}") for s in STATUSES if counts[s])
    rows = []
    for c in cat["checks"]:
        detail = esc(mask(c.get("actual") or c.get("reason") or ""))
        links = "".join(artifacts.render(a, embed=False) for a in c.get("artifacts") or [])
        sev = c.get("severity", "")
        rows.append([
            f'<td class="id">{esc(c["id"])}</td>', f"<td>{esc(c['title'])}</td>", f"<td>{badge(c['status'])}</td>",
            f"<td>{badge(sev, sev.capitalize()) if sev else ''}</td>", f"<td>{esc(', '.join(_features_of(c)))}</td>",
            f'<td class="detail">{detail}{links}</td>',
        ])
    is_open = " open" if counts["fail"] or counts["not_implemented"] else ""
    return (
        f'<details class="category"{is_open}><summary><h3>{esc(cat["title"])}</h3>{summary}</summary>'
        + table(["ID", "Check", "Status", "Severity", "Feature", "Result"], rows, "No check in this category.")
        + "</details>"
    )


def render_context(data: dict, changes: list[tuple[str, str, str, str]] | None) -> str:
    scope = data["scope"]
    parts = [
        "<h2 id=\"scope\">Scope and environment</h2>",
        f"<p><strong>Targets:</strong> {esc(', '.join(scope.get('targets', [])))}</p>",
        f"<p><strong>Excluded:</strong> {esc(', '.join(scope.get('excluded', [])) or 'nothing')}</p>",
    ]
    if scope.get("notes"):
        parts.append(f"<p>{esc(scope['notes'])}</p>")
    env_rows = [[f"<td>{esc(e.get('name', ''))}</td>", f"<td>{esc(e.get('version', ''))}</td>",
                 f'<td class="detail"><code>{esc(e.get("image", ""))}</code></td>'] for e in data.get("environment", [])]
    parts.append(table(["Tool", "Version", "Image"], env_rows, "No environment recorded."))
    if changes is not None:
        rows = [[f'<td class="id">{esc(cid)}</td>', f"<td>{esc(title)}</td>", f"<td>{badge(old)}</td>", f"<td>{badge(new)}</td>"]
                for cid, title, old, new in changes]
        parts.append('<h2 id="changes">Changes since the previous run</h2>')
        parts.append(table(["ID", "Check", "Before", "Now"], rows, "No status changed."))
    return "".join(parts)


def render(data: dict, css: str, artifacts: Artifacts, previous: dict | None, source_hash: str) -> str:
    checks = all_checks(data)
    counts = Counter(c["status"] for c in checks)
    sev_counts = Counter(c.get("severity", "info") for c in checks if c["status"] in FAILING)
    result, reasons = verdict(data, checks)
    style = css + dynamic_css(counts, sev_counts)
    style_hash = base64.b64encode(hashlib.sha256(style.encode("utf-8")).digest()).decode("ascii")
    csp = f"default-src 'none'; img-src data:; style-src 'sha256-{style_hash}'; base-uri 'none'; form-action 'none'"
    sections = [("findings", "Findings"), ("gaps", "Implementation gaps"), ("tasks", "Proposed tasks"),
                ("features", "Features"), ("measures", "Security measures"), ("checks", "All checks"), ("scope", "Scope")]
    toc = "".join(f'<a href="#{sid}">{esc(title)}</a>' for sid, title in sections)
    changes = changes_since(previous, checks) if previous else None
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        f'<meta http-equiv="Content-Security-Policy" content="{esc(csp)}">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer">'
        f"<title>Qualification - {esc(data['project']['name'])} - {esc(data['run']['id'])}</title>"
        f"<style>{style}</style></head><body><main>"
        + render_header(data, result, reasons)
        + f'<nav class="toc">{toc}</nav>'
        + render_overview(counts, sev_counts)
        + f'<h2 id="findings">Findings</h2>{render_findings(checks, artifacts)}'
        + f'<h2 id="gaps">Implementation gaps</h2>{render_gaps(data)}'
        + f'<h2 id="tasks">Proposed tasks</h2>{render_tasks(data)}'
        + f'<h2 id="features">Features</h2>{render_features(data, checks)}'
        + f'<h2 id="measures">Security measures</h2>{render_measures(data)}'
        + '<h2 id="checks">All checks</h2>' + "".join(render_category(c, artifacts) for c in data["categories"])
        + render_context(data, changes)
        + f"<footer>Generated {esc(generated)} by build_report.py from results.json (SHA-256 {esc(source_hash)}).</footer>"
        + "</main></body></html>\n"
    )


# --- entry point ----------------------------------------------------------------------------

def load(path: Path) -> tuple[dict | None, bytes, list[str]]:
    try:
        raw = path.read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, b"", [f"{path}: {exc}"]
    return data, raw, [f"{path}: {e}" for e in validate(data)]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the HTML qualification report from results.json.")
    parser.add_argument("results", type=Path, help="path to results.json")
    parser.add_argument("--output", type=Path, help="output file (default: report.html beside results.json)")
    parser.add_argument("--previous", type=Path, help="results.json of an earlier run, to list status changes")
    parser.add_argument("--max-image-kb", type=int, default=1500, help="largest image embedded, in KiB")
    args = parser.parse_args()

    data, raw, errors = load(args.results)
    previous = None
    if args.previous and not errors:
        previous, _, prev_errors = load(args.previous)
        errors += prev_errors
    if errors or data is None:
        print("Invalid input:", *errors, sep="\n  ", file=sys.stderr)
        return 2

    output = args.output or args.results.with_name("report.html")
    css = (Path(__file__).resolve().parent / "report.css").read_text(encoding="utf-8")
    artifacts = Artifacts(args.results.parent, output.parent, args.max_image_kb * 1024)
    page = render(data, css, artifacts, previous, hashlib.sha256(raw).hexdigest())
    output.write_text(page, encoding="utf-8")
    print(f"Report written: {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
