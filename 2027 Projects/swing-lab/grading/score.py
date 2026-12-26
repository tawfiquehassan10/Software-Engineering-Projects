"""Pillar scores from -100 to +100. Each point is listed with the fact behind it."""

ACTIVE = ("breaking out", "breaking down", "retesting", "retest failed")


def _pillar(parts):
    """parts: (points, reason) or (None, what is missing)."""
    points = sum(p for p, _ in parts if p is not None)
    return {"score": max(-100.0, min(100.0, points)),
            "reasons": [(round(p, 1), why) for p, why in parts if p is not None],
            "missing": [why for p, why in parts if p is None]}


def _clip(x, limit):
    return max(-limit, min(limit, x))


def chart_pillar(e):
    parts, daily, weekly = [], e["trend"]["1d"], e["trend"]["5d"]
    votes = [v for v in daily["checks"].values() if v is not None] if daily else []
    if votes and daily["label"] != "Unknown":
        parts.append((45 * (2 * sum(votes) / len(votes) - 1), f"daily trend: {sum(votes)} of {len(votes)} checks are bullish"))
    else:
        parts.append((None, "daily trend"))
    if weekly and weekly["label"] != "Unknown":
        parts.append(({"Up": 15, "Down": -15}.get(weekly["label"], 0), f"bigger picture (5d): {weekly['label']}"))
    else:
        parts.append((None, "bigger-picture trend"))
    label = e["regime"]["label"]
    parts.append(({"Bull": 15, "Bear": -15}.get(label, 0), f"market regime: {label}") if label else (None, "market regime"))
    pattern = next((p for p in e["patterns"] if p.direction != "neutral"), None)
    if pattern is None:
        parts.append((0, "no clear directional pattern"))
    else:  # shapes also appear in random prices, so this is the smaller part and volume matters
        weight = (1 if pattern.stage in ACTIVE else 0.5) * (1 if pattern.volume_confirmed else 0.5)
        side = 1 if pattern.direction == "bullish" else -1
        volume = {True: ", strong volume", False: ", weak volume", None: ""}[pattern.volume_confirmed]
        parts.append((side * 25 * weight * pattern.fit / 100, f"{pattern.name}, {pattern.stage}{volume}"))
    return _pillar(parts)


def momentum_pillar(e):
    parts, m, v = [], e["momentum"], e["volume"]
    rsi = {"strong": 15, "overbought": 5, "neutral": 0, "oversold": -5, "weak": -15}
    parts.append((rsi[m["rsi_state"]], f"RSI {m['rsi']:.0f}, {m['rsi_state']}") if m["rsi_state"] else (None, "RSI"))
    if m["macd"]:
        side = 1 if m["macd"] == "bullish" else -1
        parts.append((side * (15 if m["macd_widening"] else 8), f"MACD {m['macd']}" + (", widening" if m["macd_widening"] else "")))
    else:
        parts.append((None, "MACD"))
    if m["divergence"]:
        parts.append((15 if m["divergence"] == "bullish" else -15, f"{m['divergence']} RSI divergence"))
    if v["state"]:
        parts.append(({"accumulation": 30, "distribution": -30}.get(v["state"], 0), f"volume: {v['state']}"))
    else:
        parts.append((None, "volume"))
    qqq = e["relative_strength"].get("QQQ")
    if qqq:
        for span, gap in qqq.items():
            parts.append((None, f"{span} strength against QQQ") if gap is None else
                         (12.5 * _clip(gap / 10, 1), f"{gap:+.1f} points against QQQ over {span}"))
    return _pillar(parts)


def catalyst_pillar(r):
    """Only checkable facts score. Headlines never do."""
    if r is None:
        return {"score": 0.0, "reasons": [], "missing": ["all catalysts"]}
    parts, late = [], [f for f in r["filings"] or [] if f["type"].upper().startswith("NT 10")]
    if r["kind"] != "ETF":
        if r["ratings"] is None:
            parts.append((None, "analyst changes"))
        else:
            ups = sum(x["action"] == "upgrade" for x in r["ratings"])
            downs = sum(x["action"] == "downgrade" for x in r["ratings"])
            parts.append((_clip(15 * (ups - downs), 30), f"{ups} analyst upgrade(s) and {downs} downgrade(s) in 30 days"))
            both = [(x["target"], x["prior_target"]) for x in r["ratings"] if x["target"] and x["prior_target"]]
            if len(both) >= 3:
                up, down = sum(a > b for a, b in both), sum(a < b for a, b in both)
                parts.append((20 * (up - down) / len(both), f"price targets: {up} raised, {down} cut"))
        last = r["last_earnings"]
        if last is None:
            parts.append((None, "last earnings"))
        elif last["age_days"] <= 60:
            if last["surprise_pct"] is not None:
                beat = last["surprise_pct"]
                parts.append((10 if beat >= 2 else -15 if beat <= -2 else 0, f"earnings on {last['date']}: {beat:+.1f}% against estimates"))
            if last["reaction_vs_qqq"] is not None:
                move = last["reaction_vs_qqq"]
                parts.append((_clip(3 * move, 25), f"next-session reaction to earnings: {move:+.1f} points against QQQ"))
        if r["next_earnings"] is None:
            parts.append((None, "next earnings date"))
        if r["filings"] is None:
            parts.append((None, "filings"))
        elif late:
            parts.append((-25, f"notice of a late financial report ({late[0]['type']}, {late[0]['date']})"))
    result = _pillar(parts)
    result["missing"] += [m for m in r["missing"] if m.startswith(("Fed", "US"))]
    return result


def reward_pillar(setup):
    if setup is None:
        return {"score": 0.0, "reasons": [], "missing": ["a sensible trade setup"]}
    # 1:1.5 is worth nothing, 1:3 or better is full marks.
    return _pillar([(_clip((setup.risk_reward - 1.5) / 1.5 * 100, 100), f"risk-to-reward 1:{setup.risk_reward:.1f} to target 1")])
