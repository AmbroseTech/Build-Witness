from __future__ import annotations

import csv
import hashlib
import io
from collections import defaultdict
from datetime import date, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.analytics import AnalyticsImport, AnalyticsInsight, AnalyticsRecord
from app.models.content import ContentDraft
from app.models.stories import Story


def parse_csv_preview(csv_text: str, mapping: dict[str, str] | None = None) -> dict[str, Any]:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="CSV has no header row")

    headers = [h.strip() for h in reader.fieldnames if h]
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    col_map = mapping or {}

    def get_val(row: dict[str, str], canonical: str, *aliases: str) -> str:
        mapped = col_map.get(canonical)
        if mapped and mapped in row:
            return (row.get(mapped) or "").strip()
        for key in (canonical, *aliases):
            for rk, rv in row.items():
                if rk and rk.strip().lower() == key.lower():
                    return (rv or "").strip()
        return ""

    def parse_int(val: str) -> int:
        if not val:
            return 0
        try:
            return max(0, int(float(val.replace(",", ""))))
        except ValueError:
            return 0

    for idx, raw in enumerate(reader, start=2):
        date_str = get_val(raw, "metric_date", "date", "published_at", "day")
        try:
            parsed_date = datetime.fromisoformat(date_str[:10]).date() if date_str else date.today()
        except ValueError:
            errors.append(f"Row {idx}: invalid date '{date_str}'")
            continue

        platform = (get_val(raw, "platform", "network", "channel") or "x_post").lower()
        title = get_val(raw, "post_title", "title", "post", "content") or f"Post on {parsed_date.isoformat()}"
        impressions = parse_int(get_val(raw, "impressions", "views"))
        reach = parse_int(get_val(raw, "reach"))
        likes = parse_int(get_val(raw, "likes", "reactions"))
        comments = parse_int(get_val(raw, "comments", "replies"))
        reposts = parse_int(get_val(raw, "reposts", "retweets"))
        shares = parse_int(get_val(raw, "shares"))
        clicks = parse_int(get_val(raw, "clicks", "link_clicks"))
        engagements = likes + comments + reposts + shares + clicks
        eng_rate = round((engagements / impressions) * 100.0, 2) if impressions > 0 else 0.0

        rows.append(
            {
                "metric_date": parsed_date.isoformat(),
                "platform": platform,
                "content_type": get_val(raw, "content_type", "format") or platform,
                "post_title": title[:300],
                "impressions": impressions,
                "reach": reach or impressions,
                "likes": likes,
                "comments": comments,
                "reposts": reposts,
                "shares": shares,
                "clicks": clicks,
                "engagement_rate": eng_rate,
            }
        )

    return {"headers": headers, "preview_rows": rows[:50], "total_rows": len(rows), "errors": errors}


def confirm_csv_import(
    db: Session,
    workspace_id: str,
    user_id: str,
    filename: str,
    csv_text: str,
    mapping: dict[str, str] | None = None,
    project_id: str | None = None,
) -> AnalyticsImport:
    parsed = parse_csv_preview(csv_text, mapping=mapping)
    imp = AnalyticsImport(
        workspace_id=workspace_id,
        uploaded_by=user_id,
        filename=filename[:250],
        source="manual_csv",
        status="completed",
        column_mapping=mapping or {},
    )
    db.add(imp)
    db.flush()

    imported = 0
    skipped = 0
    for r in parsed["preview_rows"]:
        dedup_key = hashlib.sha256(
            f"{workspace_id}:{r['platform']}:{r['metric_date']}:{r['post_title'].lower()}".encode("utf-8")
        ).hexdigest()
        existing = db.scalar(
            select(AnalyticsRecord).where(
                AnalyticsRecord.workspace_id == workspace_id,
                AnalyticsRecord.dedup_key == dedup_key,
            )
        )
        if existing:
            skipped += 1
            continue
        db.add(
            AnalyticsRecord(
                workspace_id=workspace_id,
                project_id=project_id,
                import_id=imp.id,
                platform=r["platform"],
                content_type=r["content_type"],
                post_title=r["post_title"],
                metric_date=date.fromisoformat(r["metric_date"]),
                metric_source="manual_csv",
                dedup_key=dedup_key,
                impressions=r["impressions"],
                reach=r["reach"],
                likes=r["likes"],
                comments=r["comments"],
                reposts=r["reposts"],
                shares=r["shares"],
                clicks=r["clicks"],
                engagement_rate=r["engagement_rate"],
            )
        )
        imported += 1

    imp.rows_imported = imported
    imp.rows_skipped_duplicate = skipped
    db.commit()
    db.refresh(imp)
    return imp


def undo_analytics_import(db: Session, workspace_id: str, import_id: str) -> AnalyticsImport:
    imp = db.scalar(
        select(AnalyticsImport).where(AnalyticsImport.id == import_id, AnalyticsImport.workspace_id == workspace_id)
    )
    if not imp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Import not found")
    for rec in db.scalars(select(AnalyticsRecord).where(AnalyticsRecord.import_id == imp.id)).all():
        db.delete(rec)
    imp.status = "undone"
    db.commit()
    db.refresh(imp)
    return imp


def build_analytics_dashboard(db: Session, workspace_id: str) -> dict[str, Any]:
    records = db.scalars(
        select(AnalyticsRecord)
        .where(AnalyticsRecord.workspace_id == workspace_id)
        .order_by(AnalyticsRecord.metric_date.asc())
    ).all()

    unshared_stories = db.scalars(
        select(Story).where(
            Story.workspace_id == workspace_id,
            Story.status == "approved",
            Story.deleted_at.is_(None),
        )
    ).all()
    unpublished_drafts = db.scalars(
        select(ContentDraft).where(
            ContentDraft.workspace_id == workspace_id,
            ContentDraft.status.in_(["draft", "awaiting_approval", "approved"]),
            ContentDraft.deleted_at.is_(None),
        )
    ).all()

    if not records:
        return {
            "has_data": False,
            "sample_size": 0,
            "sources": [],
            "totals": {"impressions": 0, "likes": 0, "comments": 0, "clicks": 0, "avg_engagement_rate": 0.0},
            "time_series": [],
            "by_platform": [],
            "top_posts": [],
            "insights": [
                {
                    "title": "No analytics records imported yet",
                    "explanation": "Import a CSV export from X, LinkedIn, or Dev.to to analyze real engagement trends. BuildWitness never fabricates metrics.",
                    "sample_size": 0,
                    "time_range": "none",
                }
            ],
            "unshared_stories_count": len(unshared_stories),
            "unpublished_drafts_count": len(unpublished_drafts),
        }

    by_date: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"date": "", "impressions": 0, "engagements": 0, "posts": 0}
    )
    by_plat: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"platform": "", "impressions": 0, "likes": 0, "comments": 0, "clicks": 0, "posts": 0, "rate_sum": 0.0}
    )
    sources = sorted({r.metric_source for r in records})

    for r in records:
        dkey = r.metric_date.isoformat()
        by_date[dkey]["date"] = dkey
        by_date[dkey]["impressions"] += r.impressions
        by_date[dkey]["engagements"] += r.likes + r.comments + r.reposts + r.shares + r.clicks
        by_date[dkey]["posts"] += 1

        p = by_plat[r.platform]
        p["platform"] = r.platform
        p["impressions"] += r.impressions
        p["likes"] += r.likes
        p["comments"] += r.comments
        p["clicks"] += r.clicks
        p["posts"] += 1
        p["rate_sum"] += r.engagement_rate

    platform_list = [
        {
            "platform": v["platform"],
            "impressions": v["impressions"],
            "likes": v["likes"],
            "comments": v["comments"],
            "clicks": v["clicks"],
            "posts": v["posts"],
            "avg_engagement_rate": round(v["rate_sum"] / max(1, v["posts"]), 2),
        }
        for v in by_plat.values()
    ]
    platform_list.sort(key=lambda x: x["impressions"], reverse=True)

    top_posts = sorted(records, key=lambda r: (r.engagement_rate, r.impressions), reverse=True)[:5]
    time_range = f"{records[0].metric_date.isoformat()} to {records[-1].metric_date.isoformat()}"
    best_plat = platform_list[0]

    insights = [
        {
            "title": f"Highest historical reach on {best_plat['platform']}",
            "explanation": (
                f"Across {len(records)} recorded post(s) ({time_range}), {best_plat['platform']} accumulated "
                f"{best_plat['impressions']} impressions with {best_plat['avg_engagement_rate']}% average engagement. "
                f"Small sample sizes indicate correlation only, not causation."
            ),
            "sample_size": len(records),
            "time_range": time_range,
        },
        {
            "title": f"{len(unpublished_drafts)} draft(s) awaiting publication",
            "explanation": f"You have {len(unshared_stories)} approved story/stories and {len(unpublished_drafts)} unpublished draft(s) ready to review.",
            "sample_size": len(unpublished_drafts),
            "time_range": "current",
        },
    ]

    total_impressions = sum(r.impressions for r in records)
    return {
        "has_data": True,
        "sample_size": len(records),
        "time_range": time_range,
        "sources": sources,
        "totals": {
            "impressions": total_impressions,
            "likes": sum(r.likes for r in records),
            "comments": sum(r.comments for r in records),
            "clicks": sum(r.clicks for r in records),
            "avg_engagement_rate": round(sum(r.engagement_rate for r in records) / len(records), 2),
        },
        "time_series": [by_date[k] for k in sorted(by_date.keys())],
        "by_platform": platform_list,
        "top_posts": [
            {
                "id": r.id,
                "post_title": r.post_title,
                "platform": r.platform,
                "metric_date": r.metric_date.isoformat(),
                "metric_source": r.metric_source,
                "impressions": r.impressions,
                "likes": r.likes,
                "comments": r.comments,
                "engagement_rate": r.engagement_rate,
            }
            for r in top_posts
        ],
        "insights": insights,
        "unshared_stories_count": len(unshared_stories),
        "unpublished_drafts_count": len(unpublished_drafts),
    }
