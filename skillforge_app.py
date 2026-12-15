"""
SkillForge Studio - Personal Skill Growth Tracker
A zero-dependency Python web application that runs in any browser with a
highly customizable, gamified desktop-style UI, persistent JSON storage,
XP & achievement system, live Pomodoro/focus timer, analytics, and CSV/PDF export.
"""

import csv
import io
import json
import os
import socket
import threading
import uuid
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "skills_data.json")

DEFAULT_SETTINGS = {
    "user_name": "Ravi",
    "workspace_name": "SkillForge Studio",
    "tagline": "Craft mastery one focused session at a time.",
    "weekly_goal_hours": 12.0,
    "theme": "vibrant",
    "custom_color": "#4f46e5",
    "mode": "light",
    "density": "comfortable",
    "radius": "rounded",
    "bg_style": "aurora",
    "font_style": "sans",
}

DEFAULT_SKILLS = [
    {
        "id": "sk-py01",
        "name": "Python Programming",
        "category": "Programming",
        "level": "Intermediate",
        "progress": 72,
        "hours_practiced": 28.5,
        "target_hours": 40.0,
        "status": "In Progress",
        "notes": "Lists, dictionaries, file handling, and modular web apps.",
        "updated_at": "2026-12-12 18:30",
    },
    {
        "id": "sk-da02",
        "name": "Data Structures & Logic",
        "category": "Computer Science",
        "level": "Intermediate",
        "progress": 60,
        "hours_practiced": 18.0,
        "target_hours": 30.0,
        "status": "In Progress",
        "notes": "Sorting, searching, trees, and problem-solving drills.",
        "updated_at": "2026-12-11 20:15",
    },
    {
        "id": "sk-ui03",
        "name": "UI/UX & Web Design",
        "category": "Design",
        "level": "Advanced",
        "progress": 90,
        "hours_practiced": 36.0,
        "target_hours": 40.0,
        "status": "Mastered",
        "notes": "Responsive layouts, accessibility, and design systems.",
        "updated_at": "2026-12-10 16:00",
    },
    {
        "id": "sk-cm04",
        "name": "Technical Presentation",
        "category": "Communication",
        "level": "Beginner",
        "progress": 35,
        "hours_practiced": 7.0,
        "target_hours": 20.0,
        "status": "In Progress",
        "notes": "Structuring project demos and concise storytelling.",
        "updated_at": "2026-12-09 14:45",
    },
    {
        "id": "sk-sq05",
        "name": "SQL & Database Modeling",
        "category": "Data",
        "level": "Beginner",
        "progress": 20,
        "hours_practiced": 4.0,
        "target_hours": 20.0,
        "status": "Planned",
        "notes": "Joins, indexing, normalization, and query tuning.",
        "updated_at": "2026-12-08 11:20",
    },
]

DEFAULT_LOGS = [
    {
        "id": "lg-01",
        "skill_id": "sk-py01",
        "skill_name": "Python Programming",
        "hours": 2.5,
        "note": "Built modular JSON persistence layer",
        "timestamp": "2026-12-12 18:30",
    },
    {
        "id": "lg-02",
        "skill_id": "sk-da02",
        "skill_name": "Data Structures & Logic",
        "hours": 1.5,
        "note": "Practiced dictionary lookup optimizations",
        "timestamp": "2026-12-11 20:15",
    },
    {
        "id": "lg-03",
        "skill_id": "sk-ui03",
        "skill_name": "UI/UX & Web Design",
        "hours": 2.0,
        "note": "Designed desktop application shell and theme tokens",
        "timestamp": "2026-12-10 16:00",
    },
]


def now_str():
    """Return formatted current local timestamp."""
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def build_default_data():
    """Create a fresh copy of default application state."""
    return {
        "skills": [dict(s) for s in DEFAULT_SKILLS],
        "logs": [dict(l) for l in DEFAULT_LOGS],
        "settings": dict(DEFAULT_SETTINGS),
    }


def load_data():
    """Load persistent tracker state from JSON file, creating defaults if missing."""
    if not os.path.exists(DATA_FILE):
        initial = build_default_data()
        save_data(initial)
        return initial

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        data = {}

    data.setdefault("skills", [dict(s) for s in DEFAULT_SKILLS])
    data.setdefault("logs", [dict(l) for l in DEFAULT_LOGS])
    settings = dict(DEFAULT_SETTINGS)
    settings.update(data.get("settings", {}))
    data["settings"] = settings
    return data


def save_data(data):
    """Persist tracker state safely to JSON file."""
    with open(DATA_FILE, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def clamp_number(value, low, high, fallback):
    """Safely parse and clamp a numeric input."""
    try:
        num = float(value)
    except (TypeError, ValueError):
        return fallback
    return max(low, min(high, num))


def derive_status(progress, explicit_status=None):
    """Determine skill status from progress unless explicitly paused."""
    if explicit_status == "Paused" and progress < 100:
        return "Paused"
    if progress >= 85 or explicit_status == "Mastered":
        return "Mastered"
    if progress <= 0 and explicit_status == "Planned":
        return "Planned"
    return "In Progress"


def filter_skills(skills, search="", category="All", status="All", level="All", sort_by="recent"):
    """Filter and sort skills list using keyword search and attributes."""
    search_q = search.strip().lower()
    result = []
    for skill in skills:
        if category and category != "All" and skill.get("category") != category:
            continue
        if status and status != "All" and skill.get("status") != status:
            continue
        if level and level != "All" and skill.get("level") != level:
            continue
        if search_q:
            haystack = " ".join([
                str(skill.get("name", "")),
                str(skill.get("category", "")),
                str(skill.get("notes", "")),
                str(skill.get("level", "")),
            ]).lower()
            if search_q not in haystack:
                continue
        result.append(skill)

    if sort_by == "progress":
        result.sort(key=lambda s: s.get("progress", 0), reverse=True)
    elif sort_by == "hours":
        result.sort(key=lambda s: s.get("hours_practiced", 0), reverse=True)
    elif sort_by == "name":
        result.sort(key=lambda s: str(s.get("name", "")).lower())
    else:
        result.sort(key=lambda s: str(s.get("updated_at", "")), reverse=True)
    return result


def compute_rank_title(level_num):
    """Return a motivating SkillForge rank title for the user's XP level."""
    ranks = [
        (15, "Grandmaster"),
        (10, "Master Architect"),
        (6, "Skill Specialist"),
        (3, "Focused Builder"),
        (1, "Apprentice"),
    ]
    for threshold, title in ranks:
        if level_num >= threshold:
            return title
    return "Apprentice"


def compute_analytics(skills, logs):
    """Summarize metrics, XP level, and unlocked achievements across skills and logs."""
    total_skills = len(skills)
    total_hours = 0.0
    progress_sum = 0.0
    mastered_count = 0
    in_progress_count = 0
    category_map = {}
    level_counts = {"Beginner": 0, "Intermediate": 0, "Advanced": 0, "Expert": 0}
    status_counts = {"Planned": 0, "In Progress": 0, "Mastered": 0, "Paused": 0}

    for skill in skills:
        hours = float(skill.get("hours_practiced", 0))
        progress = float(skill.get("progress", 0))
        cat = skill.get("category") or "General"
        lvl = skill.get("level") or "Beginner"
        st = skill.get("status") or "In Progress"

        total_hours += hours
        progress_sum += progress

        if st == "Mastered":
            mastered_count += 1
        elif st == "In Progress":
            in_progress_count += 1

        level_counts[lvl] = level_counts.get(lvl, 0) + 1
        status_counts[st] = status_counts.get(st, 0) + 1

        if cat not in category_map:
            category_map[cat] = {"category": cat, "count": 0, "hours": 0.0, "progress_sum": 0.0}
        category_map[cat]["count"] += 1
        category_map[cat]["hours"] += hours
        category_map[cat]["progress_sum"] += progress

    categories = []
    for entry in category_map.values():
        avg_prog = round(entry["progress_sum"] / entry["count"], 1) if entry["count"] else 0.0
        categories.append({
            "category": entry["category"],
            "count": entry["count"],
            "hours": round(entry["hours"], 1),
            "avg_progress": avg_prog,
        })
    categories.sort(key=lambda item: item["hours"], reverse=True)

    avg_progress = round(progress_sum / total_skills, 1) if total_skills else 0.0
    top_skills = sorted(skills, key=lambda s: (s.get("progress", 0), s.get("hours_practiced", 0)), reverse=True)[:5]

    xp = int(round(total_hours * 100 + mastered_count * 250 + len(logs) * 25))
    xp_level = (xp // 1000) + 1
    xp_in_level = xp % 1000
    xp_pct = round((xp_in_level / 1000.0) * 100)

    unique_days = {str(lg.get("timestamp", ""))[:10] for lg in logs if lg.get("timestamp")}
    streak_days = max(1, len(unique_days)) if logs else 0

    achievements = [
        {"icon": "🌱", "title": "First Spark", "desc": "Track your first skill", "unlocked": total_skills >= 1},
        {"icon": "⏱️", "title": "Deep Focus", "desc": "Log 20+ practice hours", "unlocked": total_hours >= 20},
        {"icon": "🧭", "title": "Polymath", "desc": "Explore 3+ categories", "unlocked": len(categories) >= 3},
        {"icon": "🏆", "title": "Mastery", "desc": "Reach 85%+ on a skill", "unlocked": mastered_count >= 1},
        {"icon": "🔥", "title": "Centurion", "desc": "Reach 80+ total hours", "unlocked": total_hours >= 80},
    ]

    return {
        "total_skills": total_skills,
        "mastered_count": mastered_count,
        "in_progress_count": in_progress_count,
        "total_hours": round(total_hours, 1),
        "avg_progress": avg_progress,
        "total_sessions": len(logs),
        "categories": categories,
        "level_counts": level_counts,
        "status_counts": status_counts,
        "top_skills": top_skills,
        "xp": xp,
        "xp_level": xp_level,
        "xp_in_level": xp_in_level,
        "xp_pct": xp_pct,
        "rank_title": compute_rank_title(xp_level),
        "streak_days": streak_days,
        "achievements": achievements,
    }


def add_skill(data, payload):
    """Create and store a new skill entry."""
    name = str(payload.get("name", "")).strip()
    if not name:
        return None, "Skill name is required."

    progress = int(round(clamp_number(payload.get("progress", 0), 0, 100, 0)))
    hours = round(clamp_number(payload.get("hours_practiced", 0), 0, 10000, 0), 1)
    target = round(clamp_number(payload.get("target_hours", 20), 1, 10000, 20), 1)
    explicit_status = str(payload.get("status", "")).strip()

    skill = {
        "id": "sk-" + uuid.uuid4().hex[:6],
        "name": name,
        "category": str(payload.get("category", "General")).strip() or "General",
        "level": str(payload.get("level", "Beginner")).strip() or "Beginner",
        "progress": progress,
        "hours_practiced": hours,
        "target_hours": target,
        "status": derive_status(progress, explicit_status),
        "notes": str(payload.get("notes", "")).strip(),
        "updated_at": now_str(),
    }
    data["skills"].insert(0, skill)
    save_data(data)
    return skill, None


def update_skill(data, skill_id, payload):
    """Update an existing skill entry by ID."""
    for skill in data["skills"]:
        if skill["id"] == skill_id:
            if "name" in payload:
                name = str(payload["name"]).strip()
                if not name:
                    return None, "Skill name cannot be empty."
                skill["name"] = name
            if "category" in payload:
                skill["category"] = str(payload["category"]).strip() or "General"
            if "level" in payload:
                skill["level"] = str(payload["level"]).strip() or "Beginner"
            if "progress" in payload:
                skill["progress"] = int(round(clamp_number(payload["progress"], 0, 100, skill["progress"])))
            if "hours_practiced" in payload:
                skill["hours_practiced"] = round(
                    clamp_number(payload["hours_practiced"], 0, 10000, skill["hours_practiced"]), 1
                )
            if "target_hours" in payload:
                skill["target_hours"] = round(
                    clamp_number(payload["target_hours"], 1, 10000, skill["target_hours"]), 1
                )
            if "notes" in payload:
                skill["notes"] = str(payload["notes"]).strip()

            explicit_status = payload.get("status", skill.get("status"))
            skill["status"] = derive_status(skill["progress"], explicit_status)
            skill["updated_at"] = now_str()
            save_data(data)
            return skill, None
    return None, "Skill not found."


def delete_skill(data, skill_id):
    """Delete a skill by ID."""
    original_len = len(data["skills"])
    data["skills"] = [s for s in data["skills"] if s["id"] != skill_id]
    if len(data["skills"]) == original_len:
        return False
    save_data(data)
    return True


def log_practice(data, payload):
    """Log practice hours for a skill and recalculate progress."""
    skill_id = str(payload.get("skill_id", "")).strip()
    hours = round(clamp_number(payload.get("hours", 0), 0.1, 240, 0), 1)
    if hours <= 0:
        return None, "Practice hours must be greater than 0."

    for skill in data["skills"]:
        if skill["id"] == skill_id:
            prev_status = skill.get("status")
            skill["hours_practiced"] = round(float(skill.get("hours_practiced", 0)) + hours, 1)
            if payload.get("progress") not in (None, ""):
                skill["progress"] = int(round(clamp_number(payload["progress"], 0, 100, skill["progress"])))
            else:
                target = max(1.0, float(skill.get("target_hours", 20)))
                auto_prog = int(round(min(100.0, (skill["hours_practiced"] / target) * 100.0)))
                skill["progress"] = max(int(skill.get("progress", 0)), auto_prog)

            if payload.get("level"):
                skill["level"] = str(payload["level"]).strip()

            skill["status"] = derive_status(skill["progress"], skill.get("status"))
            skill["updated_at"] = now_str()

            log_entry = {
                "id": "lg-" + uuid.uuid4().hex[:6],
                "skill_id": skill["id"],
                "skill_name": skill["name"],
                "hours": hours,
                "note": str(payload.get("note", "")).strip() or "Logged practice session",
                "timestamp": now_str(),
            }
            data["logs"].insert(0, log_entry)
            data["logs"] = data["logs"][:100]
            save_data(data)
            celebrate = skill["status"] == "Mastered" and prev_status != "Mastered"
            return {"skill": skill, "log": log_entry, "celebrate": celebrate}, None

    return None, "Selected skill was not found."


def build_csv(skills):
    """Serialize skills list into CSV text using Python's csv module."""
    output = io.StringIO()
    fieldnames = [
        "id", "name", "category", "level", "progress",
        "hours_practiced", "target_hours", "status", "notes", "updated_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for skill in skills:
        writer.writerow({key: skill.get(key, "") for key in fieldnames})
    return output.getvalue()


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SkillForge Studio — Personal Skill Growth Tracker</title>
  <style>
    :root {
      --accent: #8b1e28;
      --accent-2: #d94854;
      --accent-soft: rgba(139, 30, 40, 0.13);
      --bg: #f1eff4;
      --surface: rgba(255, 255, 255, 0.88);
      --surface-solid: #ffffff;
      --surface-alt: #f7f5fa;
      --border: rgba(27, 23, 35, 0.1);
      --text: #18141f;
      --muted: #665e73;
      --success: #0f7a4c;
      --success-bg: #dff7eb;
      --warn: #b45309;
      --warn-bg: #fef3c7;
      --info: #1d4ed8;
      --info-bg: #dbeafe;
      --shadow: 0 10px 30px rgba(18, 14, 28, 0.07);
      --radius: 16px;
      --radius-sm: 10px;
      --pad: 18px;
      --sidebar-w: 262px;
      --font: "Segoe UI", Inter, system-ui, -apple-system, sans-serif;
    }

    [data-theme="vibrant"] { --accent: #4f46e5; --accent-2: #ec4899; --accent-3: #f59e0b; --accent-soft: rgba(99, 102, 241, 0.15); }
    [data-theme="indigo"] { --accent: #4338ca; --accent-2: #6366f1; --accent-3: #38bdf8; --accent-soft: rgba(67, 56, 202, 0.14); }
    [data-theme="emerald"] { --accent: #0f766e; --accent-2: #14b8a6; --accent-3: #22c55e; --accent-soft: rgba(15, 118, 110, 0.14); }
    [data-theme="violet"] { --accent: #7c3aed; --accent-2: #ec4899; --accent-3: #a855f7; --accent-soft: rgba(124, 58, 237, 0.14); }
    [data-theme="amber"] { --accent: #c2410c; --accent-2: #f59e0b; --accent-3: #fb7185; --accent-soft: rgba(194, 65, 12, 0.14); }
    [data-theme="ocean"] { --accent: #0284c7; --accent-2: #06b6d4; --accent-3: #6366f1; --accent-soft: rgba(2, 132, 199, 0.14); }
    [data-theme="crimson"] { --accent: #8b1e28; --accent-2: #e11d48; --accent-3: #f59e0b; --accent-soft: rgba(139, 30, 40, 0.13); }

    [data-mode="dark"] {
      --bg: #0c0b10;
      --surface: rgba(26, 23, 34, 0.84);
      --surface-solid: #1a1722;
      --surface-alt: #231f2e;
      --border: rgba(255, 255, 255, 0.09);
      --text: #f4f2f8;
      --muted: #9e95b0;
      --success-bg: rgba(15, 122, 76, 0.25);
      --warn-bg: rgba(180, 83, 9, 0.25);
      --info-bg: rgba(29, 78, 216, 0.25);
      --shadow: 0 14px 36px rgba(0, 0, 0, 0.42);
    }

    [data-density="compact"] { --pad: 12px; }
    [data-radius="sharp"] { --radius: 7px; --radius-sm: 4px; }
    [data-font="serif"] { --font: Georgia, "Times New Roman", serif; }
    [data-font="mono"] { --font: "Cascadia Code", Consolas, monospace; }

    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: var(--font);
      background: var(--bg);
      color: var(--text);
      height: 100vh;
      overflow: hidden;
      line-height: 1.45;
      position: relative;
    }

    /* Background Styles */
    body[data-bg="aurora"]::before {
      content: "";
      position: fixed;
      inset: 0;
      pointer-events: none;
      background:
        radial-gradient(640px circle at 12% 10%, rgba(99, 102, 241, 0.18), transparent 58%),
        radial-gradient(560px circle at 88% 16%, rgba(236, 72, 153, 0.16), transparent 56%),
        radial-gradient(540px circle at 78% 88%, rgba(20, 184, 166, 0.16), transparent 58%),
        radial-gradient(480px circle at 18% 85%, rgba(245, 158, 11, 0.14), transparent 58%);
      z-index: 0;
    }

    body[data-bg="dots"]::before {
      content: "";
      position: fixed;
      inset: 0;
      pointer-events: none;
      background-image: radial-gradient(var(--border) 1.2px, transparent 1.2px);
      background-size: 20px 20px;
      z-index: 0;
    }

    .app-frame { position: relative; z-index: 1; display: flex; flex-direction: column; height: 100vh; width: 100vw; }

    .titlebar {
      height: 54px;
      background: var(--surface);
      backdrop-filter: blur(14px);
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 18px;
      gap: 16px;
      flex-shrink: 0;
      z-index: 20;
    }

    .titlebar-left { display: flex; align-items: center; gap: 11px; min-width: 230px; }
    .traffic-dots { display: flex; gap: 6px; }
    .traffic-dots span { width: 11px; height: 11px; border-radius: 50%; }
    .dot-r { background: #ef4444; }
    .dot-y { background: #f59e0b; }
    .dot-g { background: #10b981; }

    .app-logo {
      width: 32px; height: 32px; border-radius: 9px;
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      color: #fff; font-weight: 900; font-size: 13px;
      display: grid; place-items: center;
      box-shadow: 0 4px 12px var(--accent-soft);
    }

    .app-name { font-size: 14px; font-weight: 800; line-height: 1.1; }
    .app-status { font-size: 11px; color: var(--muted); display: flex; align-items: center; gap: 5px; }
    .live-dot { width: 7px; height: 7px; border-radius: 50%; background: #10b981; box-shadow: 0 0 8px #10b981; }

    .cmd-search { flex: 1; max-width: 440px; position: relative; }
    .cmd-search input {
      width: 100%; padding: 7px 62px 7px 34px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--surface-alt); color: var(--text); font-size: 13px;
    }
    .cmd-search .search-ico { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); font-size: 13px; opacity: 0.65; }
    .cmd-kbd {
      position: absolute; right: 10px; top: 50%; transform: translateY(-50%);
      font-size: 10px; font-weight: 700; color: var(--muted);
      border: 1px solid var(--border); padding: 1px 6px; border-radius: 5px; background: var(--surface-solid);
    }

    .titlebar-right { display: flex; align-items: center; gap: 8px; }
    .icon-btn {
      width: 34px; height: 34px; border-radius: var(--radius-sm);
      border: 1px solid var(--border); background: var(--surface-alt);
      color: var(--text); cursor: pointer; display: grid; place-items: center; font-size: 15px;
    }
    .icon-btn:hover { border-color: var(--accent); background: var(--accent-soft); }

    .streak-pill {
      display: inline-flex; align-items: center; gap: 5px;
      padding: 5px 10px; border-radius: 999px;
      background: var(--warn-bg); color: var(--warn);
      font-size: 12px; font-weight: 800;
    }

    .avatar-pill {
      display: flex; align-items: center; gap: 8px; padding: 4px 10px 4px 5px;
      border-radius: 999px; border: 1px solid var(--border); background: var(--surface-alt);
      font-size: 12px; font-weight: 700; cursor: pointer;
    }
    .avatar-circle {
      width: 24px; height: 24px; border-radius: 50%;
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      color: #fff; font-size: 11px; font-weight: 800; display: grid; place-items: center;
    }

    .app-body {
      display: grid; grid-template-columns: var(--sidebar-w) 1fr;
      flex: 1; min-height: 0; transition: grid-template-columns 0.2s ease;
    }
    .app-body.collapsed { --sidebar-w: 72px; }
    .app-body.collapsed .hide-collapsed { display: none; }
    .app-body.collapsed .nav-btn { justify-content: center; padding: 11px; }
    .app-body.collapsed .sidebar { padding: 16px 10px; align-items: center; }

    .sidebar {
      background: var(--surface);
      backdrop-filter: blur(14px);
      border-right: 1px solid var(--border);
      padding: 18px 14px;
      display: flex; flex-direction: column; gap: 14px; overflow-y: auto;
    }

    .nav-section { font-size: 10px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); padding: 4px 10px 0; }
    .nav-list { display: flex; flex-direction: column; gap: 4px; width: 100%; }
    .nav-btn {
      display: flex; align-items: center; gap: 10px; width: 100%; padding: 10px 12px;
      border: 1px solid transparent; border-radius: var(--radius-sm);
      background: transparent; color: var(--text); font-size: 13px; font-weight: 600;
      cursor: pointer; text-align: left; transition: all 0.15s ease;
    }
    .nav-btn:hover { background: var(--surface-alt); transform: translateX(2px); }
    .nav-btn.active {
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      color: #fff; box-shadow: 0 8px 18px var(--accent-soft);
    }
    .nav-count {
      margin-left: auto; font-size: 11px; font-weight: 700; padding: 1px 7px;
      border-radius: 999px; background: var(--surface-alt); color: var(--muted);
    }
    .nav-btn.active .nav-count { background: rgba(255, 255, 255, 0.22); color: #fff; }

    .xp-card {
      margin-top: auto; width: 100%;
      background: linear-gradient(145deg, var(--accent-soft), var(--surface-alt));
      border: 1px solid var(--border); border-radius: var(--radius); padding: 14px;
    }
    .xp-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
    .xp-lvl { font-size: 12px; font-weight: 800; color: var(--accent); }
    .xp-rank { font-size: 11px; font-weight: 700; color: var(--muted); }
    .goal-row { display: flex; justify-content: space-between; font-size: 11.5px; font-weight: 700; margin: 10px 0 6px; }

    .progress-track { height: 7px; background: var(--border); border-radius: 999px; overflow: hidden; }
    .progress-fill {
      height: 100%; border-radius: 999px; transition: width 0.4s ease;
      background: linear-gradient(90deg, var(--accent), var(--accent-2));
      position: relative;
    }

    .workspace { overflow-y: auto; padding: 22px 28px 38px; }

    /* Hero Welcome Banner */
    .hero-banner {
      background: linear-gradient(125deg, var(--accent) 0%, var(--accent-2) 55%, var(--accent-3, #f59e0b) 100%);
      color: #fff;
      border-radius: var(--radius);
      padding: 24px 26px;
      margin-bottom: 16px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      box-shadow: 0 16px 36px var(--accent-soft);
      position: relative;
      overflow: hidden;
    }
    .hero-banner::after {
      content: "";
      position: absolute;
      right: -40px; top: -40px;
      width: 240px; height: 240px;
      border-radius: 50%;
      background: rgba(255, 255, 255, 0.14);
      pointer-events: none;
    }
    .hero-title-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .hero-title { font-size: 23px; font-weight: 800; letter-spacing: -0.02em; }
    .edit-name-btn {
      padding: 4px 10px; border-radius: 999px;
      border: 1px solid rgba(255, 255, 255, 0.42);
      background: rgba(255, 255, 255, 0.18); color: #fff;
      font-size: 11.5px; font-weight: 700; cursor: pointer;
      backdrop-filter: blur(6px); transition: all 0.15s ease;
    }
    .edit-name-btn:hover { background: rgba(255, 255, 255, 0.32); }
    .inline-name-editor {
      display: none; align-items: center; gap: 8px; margin-top: 8px; flex-wrap: wrap;
    }
    .inline-name-editor.open { display: flex; }
    .inline-name-editor input {
      width: 210px; padding: 6px 12px; border-radius: 999px;
      border: 1px solid rgba(255,255,255,0.55); background: rgba(255,255,255,0.94);
      color: #18141f; font-weight: 700; font-size: 13px;
    }
    .home-palette-bar {
      display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap;
      gap: 10px; padding: 10px 14px; margin-bottom: 16px;
      background: var(--surface); backdrop-filter: blur(12px);
      border: 1px solid var(--border); border-radius: var(--radius-sm);
      box-shadow: var(--shadow);
    }
    .home-palette-pills { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
    .palette-pill {
      display: inline-flex; align-items: center; gap: 6px;
      padding: 4px 11px; border-radius: 999px; border: 1.5px solid var(--border);
      background: var(--surface-alt); color: var(--text); font-size: 12px; font-weight: 700;
      cursor: pointer; transition: all 0.14s ease;
    }
    .palette-pill:hover { border-color: var(--accent); transform: translateY(-1px); }
    .palette-pill.active { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); }
    .kpi-card.kpi-c1 { border-top: 3px solid #4f46e5; }
    .kpi-card.kpi-c2 { border-top: 3px solid #059669; }
    .kpi-card.kpi-c3 { border-top: 3px solid #d97706; }
    .kpi-card.kpi-c4 { border-top: 3px solid #db2777; }
    .kpi-c1 .ring-fg { stroke: #4f46e5; }
    .kpi-c2 .ring-fg { stroke: #059669; }
    .kpi-c3 .ring-fg { stroke: #d97706; }
    .kpi-c4 .ring-fg { stroke: #db2777; }
    .skill-card { border-top: 4px solid var(--card-accent, var(--accent)); }
    .hero-title { font-size: 22px; font-weight: 800; letter-spacing: -0.02em; }
    .hero-sub { font-size: 13.5px; opacity: 0.92; margin-top: 3px; }
    .hero-actions { display: flex; gap: 10px; flex-wrap: wrap; z-index: 1; }
    .btn-glass {
      padding: 9px 15px; border-radius: var(--radius-sm);
      border: 1px solid rgba(255, 255, 255, 0.35);
      background: rgba(255, 255, 255, 0.16); color: #fff;
      font-size: 13px; font-weight: 700; cursor: pointer; backdrop-filter: blur(8px);
      transition: all 0.15s ease;
    }
    .btn-glass:hover { background: rgba(255, 255, 255, 0.28); transform: translateY(-1px); }
    .btn-glass-solid { background: #fff; color: var(--accent); border-color: #fff; }
    .btn-glass-solid:hover { background: #f8f7fa; }

    .workspace-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 14px; margin-bottom: 18px; }
    .workspace-head h1 { font-size: 21px; font-weight: 800; }
    .workspace-head p { font-size: 13px; color: var(--muted); }
    .toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }

    .btn {
      display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px;
      border-radius: var(--radius-sm); border: 1px solid var(--border);
      background: var(--surface-solid); color: var(--text); font-size: 13px; font-weight: 600;
      cursor: pointer; text-decoration: none; transition: all 0.14s ease;
    }
    .btn:hover { border-color: var(--accent); transform: translateY(-1px); }
    .btn-primary { background: linear-gradient(135deg, var(--accent), var(--accent-2)); border-color: transparent; color: #fff; box-shadow: 0 6px 16px var(--accent-soft); }
    .btn-danger { color: #dc2626; border-color: rgba(220, 38, 38, 0.28); }
    .btn-danger:hover { background: rgba(220, 38, 38, 0.08); border-color: #dc2626; }
    .btn-sm { padding: 5px 10px; font-size: 12px; }

    .view { display: none; }
    .view.active { display: block; animation: fadeIn 0.2s ease; }
    @keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }

    /* KPI Grid */
    .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 18px; }
    .kpi-card {
      background: var(--surface); backdrop-filter: blur(12px);
      border: 1px solid var(--border); border-radius: var(--radius);
      padding: var(--pad); box-shadow: var(--shadow);
      display: flex; justify-content: space-between; align-items: center; gap: 12px;
      transition: transform 0.16s ease, border-color 0.16s ease;
    }
    .kpi-card:hover { transform: translateY(-2px); border-color: var(--accent); }
    .kpi-label { font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }
    .kpi-value { font-size: 26px; font-weight: 800; margin: 3px 0 2px; font-variant-numeric: tabular-nums; }
    .kpi-sub { font-size: 12px; color: var(--muted); }

    .ring-wrap { width: 54px; height: 54px; position: relative; flex-shrink: 0; }
    .ring-wrap svg { transform: rotate(-90deg); width: 54px; height: 54px; }
    .ring-bg { fill: none; stroke: var(--border); stroke-width: 5; }
    .ring-fg { fill: none; stroke: var(--accent); stroke-width: 5; stroke-linecap: round; transition: stroke-dashoffset 0.5s ease; }
    .ring-txt { position: absolute; inset: 0; display: grid; place-items: center; font-size: 11px; font-weight: 800; }

    /* Achievements Strip */
    .ach-strip {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 18px;
    }
    .ach-item {
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-sm);
      padding: 11px 12px; display: flex; align-items: center; gap: 10px; opacity: 0.52;
      transition: all 0.2s ease;
    }
    .ach-item.unlocked {
      opacity: 1; border-color: var(--accent);
      background: linear-gradient(135deg, var(--accent-soft), var(--surface));
      box-shadow: 0 6px 16px var(--accent-soft);
    }
    .ach-ico { font-size: 20px; }
    .ach-title { font-size: 12px; font-weight: 800; }
    .ach-desc { font-size: 11px; color: var(--muted); }

    .grid-2 { display: grid; grid-template-columns: 1.35fr 1fr; gap: 18px; margin-bottom: 18px; }
    .panel {
      background: var(--surface); backdrop-filter: blur(12px);
      border: 1px solid var(--border); border-radius: var(--radius);
      padding: var(--pad); box-shadow: var(--shadow);
    }
    .panel-header { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 14px; }
    .panel-title { font-size: 15px; font-weight: 700; }

    /* Category Quick Chips + Filters */
    .chip-row { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 12px; }
    .chip {
      padding: 5px 12px; border-radius: 999px; border: 1px solid var(--border);
      background: var(--surface-alt); color: var(--muted); font-size: 12px; font-weight: 700; cursor: pointer;
    }
    .chip.active { background: var(--accent); color: #fff; border-color: var(--accent); }

    .filter-bar { display: grid; grid-template-columns: 1.7fr repeat(4, 1fr); gap: 10px; align-items: center; }
    .seg-control { display: inline-flex; padding: 3px; border-radius: var(--radius-sm); background: var(--surface-alt); border: 1px solid var(--border); }
    .seg-btn { padding: 5px 10px; border: none; background: transparent; color: var(--muted); font-size: 12px; font-weight: 700; border-radius: calc(var(--radius-sm) - 3px); cursor: pointer; }
    .seg-btn.active { background: var(--surface-solid); color: var(--text); box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08); }

    input, select, textarea {
      width: 100%; padding: 9px 11px; border-radius: var(--radius-sm);
      border: 1px solid var(--border); background: var(--surface-alt);
      color: var(--text); font-family: inherit; font-size: 13px;
    }
    input[type="color"] { padding: 3px; height: 38px; cursor: pointer; }
    input:focus, select:focus, textarea:focus { outline: 2px solid var(--accent-soft); border-color: var(--accent); }

    /* Skills Grid & Table */
    .skills-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 14px; }
    .skill-card {
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: var(--pad); box-shadow: var(--shadow); display: flex; flex-direction: column; gap: 11px;
      transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
    }
    .skill-card:hover { transform: translateY(-3px); border-color: var(--accent); box-shadow: 0 14px 28px var(--accent-soft); }
    .skill-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
    .skill-name { font-size: 15px; font-weight: 700; }
    .skill-cat { font-size: 12px; color: var(--muted); font-weight: 600; }

    .badge { display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; white-space: nowrap; }
    .badge-mastered { background: var(--success-bg); color: var(--success); }
    .badge-progress { background: var(--info-bg); color: var(--info); }
    .badge-paused { background: var(--warn-bg); color: var(--warn); }
    .badge-planned { background: var(--surface-alt); color: var(--muted); border: 1px solid var(--border); }

    .skill-meta { display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); }
    .skill-notes { font-size: 12.5px; color: var(--muted); min-height: 34px; }
    .skill-actions { display: flex; gap: 6px; margin-top: auto; padding-top: 8px; border-top: 1px solid var(--border); }

    .table-wrap { overflow-x: auto; background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); box-shadow: var(--shadow); }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { padding: 12px 14px; text-align: left; border-bottom: 1px solid var(--border); }
    th { font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); background: var(--surface-alt); }
    tr:last-child td { border-bottom: none; }
    tr:hover td { background: var(--surface-alt); }

    /* Focus Timer & Presets */
    .timer-box {
      background: linear-gradient(145deg, var(--accent-soft), var(--surface-alt));
      border: 1px solid var(--border); border-radius: var(--radius);
      padding: 18px; text-align: center; margin-bottom: 16px;
    }
    .timer-presets { display: flex; justify-content: center; gap: 6px; flex-wrap: wrap; margin-bottom: 10px; }
    .timer-display { font-size: 40px; font-weight: 800; font-variant-numeric: tabular-nums; letter-spacing: 0.04em; margin: 6px 0 12px; }
    .timer-btns { display: flex; justify-content: center; gap: 8px; flex-wrap: wrap; }

    .bar-list { display: flex; flex-direction: column; gap: 12px; }
    .bar-item-head { display: flex; justify-content: space-between; font-size: 12.5px; font-weight: 600; margin-bottom: 5px; }
    .donut-wrap { display: flex; align-items: center; gap: 22px; flex-wrap: wrap; }
    .donut-legend { display: flex; flex-direction: column; gap: 8px; flex: 1; min-width: 170px; }
    .legend-row { display: flex; justify-content: space-between; align-items: center; font-size: 13px; font-weight: 600; }
    .legend-dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; margin-right: 8px; }

    .log-list { display: flex; flex-direction: column; gap: 9px; max-height: 360px; overflow-y: auto; }
    .log-item {
      padding: 10px 12px; border-radius: var(--radius-sm); background: var(--surface-alt);
      border: 1px solid var(--border); display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; font-size: 13px;
    }
    .log-time { font-size: 11px; color: var(--muted); white-space: nowrap; }

    .form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
    .form-full { grid-column: 1 / -1; }
    .field label { display: block; font-size: 11.5px; font-weight: 700; margin-bottom: 5px; color: var(--muted); }

    .swatch-row { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
    .swatch {
      padding: 9px 11px; border-radius: var(--radius-sm); border: 2px solid var(--border);
      background: var(--surface-alt); color: var(--text); font-size: 12px; font-weight: 700;
      cursor: pointer; display: flex; align-items: center; gap: 8px;
    }
    .swatch.active { border-color: var(--accent); background: var(--accent-soft); }
    .dot { width: 13px; height: 13px; border-radius: 50%; flex-shrink: 0; }

    .modal-backdrop {
      position: fixed; inset: 0; background: rgba(12, 10, 16, 0.58);
      backdrop-filter: blur(5px); display: none; place-items: center; padding: 20px; z-index: 50;
    }
    .modal-backdrop.open { display: grid; }
    .modal {
      width: 100%; max-width: 540px; background: var(--surface-solid);
      border: 1px solid var(--border); border-radius: var(--radius);
      padding: 22px; box-shadow: 0 24px 60px rgba(0, 0, 0, 0.35);
    }
    .modal-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }

    .toast {
      position: fixed; right: 20px; bottom: 20px; background: var(--accent); color: #fff;
      padding: 11px 16px; border-radius: var(--radius-sm); font-size: 13px; font-weight: 600;
      box-shadow: 0 12px 28px rgba(0, 0, 0, 0.25); opacity: 0;
      transform: translateY(10px); pointer-events: none; transition: all 0.2s ease; z-index: 80;
    }
    .toast.show { opacity: 1; transform: translateY(0); }

    .confetti-piece {
      position: fixed; width: 9px; height: 9px; border-radius: 2px;
      pointer-events: none; z-index: 120;
      animation: confettiFall 1.3s ease-out forwards;
    }
    @keyframes confettiFall {
      0% { transform: translateY(0) rotate(0deg); opacity: 1; }
      100% { transform: translateY(220px) rotate(540deg); opacity: 0; }
    }

    .empty-state { text-align: center; padding: 34px 16px; color: var(--muted); border: 1px dashed var(--border); border-radius: var(--radius); }

    @media (max-width: 1060px) {
      .ach-strip { grid-template-columns: repeat(2, 1fr); }
    }

    @media (max-width: 980px) {
      body { height: auto; overflow: auto; }
      .app-frame { height: auto; }
      .app-body { grid-template-columns: 1fr; }
      .sidebar { border-right: none; border-bottom: 1px solid var(--border); }
      .kpi-grid { grid-template-columns: repeat(2, 1fr); }
      .grid-2 { grid-template-columns: 1fr; }
      .filter-bar { grid-template-columns: 1fr 1fr; }
      .cmd-search, .traffic-dots, .streak-pill { display: none; }
    }

    @media print {
      body { height: auto; overflow: visible; background: #fff; color: #000; }
      body::before { display: none; }
      .titlebar, .sidebar, .toolbar, .filter-bar, .chip-row, .skill-actions, .modal-backdrop, .toast, .timer-box, .hero-actions { display: none !important; }
      .app-body { display: block; }
      .workspace { overflow: visible; padding: 0; }
      .view { display: block !important; margin-bottom: 24px; }
      .panel, .kpi-card, .skill-card { box-shadow: none; break-inside: avoid; }
    }
  </style>
</head>
<body data-theme="vibrant" data-mode="light" data-density="comfortable" data-radius="rounded" data-bg="aurora" data-font="sans">
  <div class="app-frame">
    <header class="titlebar">
      <div class="titlebar-left">
        <div class="traffic-dots" aria-hidden="true">
          <span class="dot-r"></span><span class="dot-y"></span><span class="dot-g"></span>
        </div>
        <button class="icon-btn" id="btnToggleSidebar" title="Toggle Sidebar">☰</button>
        <div class="app-logo">SF</div>
        <div>
          <div class="app-name" id="topWorkspaceName">SkillForge Studio</div>
          <div class="app-status"><span class="live-dot"></span>Python JSON Sync</div>
        </div>
      </div>

      <div class="cmd-search">
        <span class="search-ico">🔍</span>
        <input type="text" id="globalSearch" placeholder="Quick search skills or jump..." />
        <span class="cmd-kbd">Ctrl K</span>
      </div>

      <div class="titlebar-right">
        <span class="streak-pill" id="streakPill">🔥 0d Streak</span>
        <button class="icon-btn" id="btnQuickMode" title="Toggle Light / Dark Mode">🌙</button>
        <button class="btn btn-primary btn-sm" id="btnOpenAddTop">＋ New Skill</button>
        <div class="avatar-pill" id="btnJumpSettings" title="Customize Studio">
          <span class="avatar-circle" id="userInitials">R</span>
          <span id="topUserName">Ravi</span>
        </div>
      </div>
    </header>

    <div class="app-body" id="appBody">
      <aside class="sidebar">
        <div class="nav-section hide-collapsed">Menu Controller</div>
        <nav class="nav-list">
          <button class="nav-btn active" data-view="dashboard">
            <span>📊</span><span class="hide-collapsed">Overview</span>
          </button>
          <button class="nav-btn" data-view="skills">
            <span>⚡</span><span class="hide-collapsed">Skills Manager</span>
            <span class="nav-count hide-collapsed" id="navSkillCount">0</span>
          </button>
          <button class="nav-btn" data-view="track">
            <span>⏱️</span><span class="hide-collapsed">Focus Studio</span>
            <span class="nav-count hide-collapsed" id="navLogCount">0</span>
          </button>
          <button class="nav-btn" data-view="analytics">
            <span>📈</span><span class="hide-collapsed">Analytics</span>
          </button>
          <button class="nav-btn" data-view="settings">
            <span>🎨</span><span class="hide-collapsed">Theme &amp; Export</span>
          </button>
        </nav>

        <div class="xp-card hide-collapsed">
          <div class="xp-head">
            <span class="xp-lvl" id="xpLevelBadge">Level 1</span>
            <span class="xp-rank" id="xpRankTitle">Apprentice</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" id="xpBar" style="width: 0%"></div>
          </div>
          <div style="font-size:11px; color:var(--muted); margin-top:4px;" id="xpSubText">0 / 1000 XP</div>

          <div class="goal-row">
            <span>Weekly Goal</span>
            <span id="sidebarGoalText">0h / 12h</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" id="sidebarGoalBar" style="width: 0%"></div>
          </div>
        </div>
      </aside>

      <main class="workspace">
        <div class="workspace-head">
          <div>
            <h1 id="pageTitle">Overview</h1>
            <p id="pageSubtitle">Real-time view of your skill growth, XP progress, and recent focus sessions.</p>
          </div>
          <div class="toolbar">
            <button class="btn" id="btnPrintPdf">🖨️ PDF Report</button>
            <a class="btn" href="/api/export/csv">⬇️ Export CSV</a>
            <button class="btn btn-primary" id="btnOpenAdd">＋ Add Skill</button>
          </div>
        </div>

        <!-- VIEW 1: Overview -->
        <section class="view active" id="view-dashboard">
          <div class="hero-banner">
            <div style="z-index:1;">
              <div class="hero-title-row">
                <div class="hero-title" id="heroGreeting">Welcome back, Ravi</div>
                <button type="button" class="edit-name-btn" id="btnEditNameInline">✏️ Edit Name</button>
              </div>
              <div class="inline-name-editor" id="inlineNameEditor">
                <input type="text" id="inlineNameInput" placeholder="Enter your name..." maxlength="40" />
                <button type="button" class="btn-glass btn-glass-solid" id="btnSaveInlineName" style="padding:6px 14px;">Save</button>
                <button type="button" class="btn-glass" id="btnCancelInlineName" style="padding:6px 12px;">Cancel</button>
              </div>
              <div class="hero-sub" id="heroTagline">Craft mastery one focused session at a time.</div>
            </div>
            <div class="hero-actions">
              <button class="btn-glass" data-jump="track">⏱️ Start Focus Timer</button>
              <button class="btn-glass btn-glass-solid" id="btnHeroAdd">＋ Forge New Skill</button>
            </div>
          </div>

          <div class="home-palette-bar">
            <span style="font-size:12px; font-weight:800; color:var(--muted);">🎨 Home Color Palette:</span>
            <div class="home-palette-pills" id="homePalettePills">
              <button type="button" class="palette-pill active" data-home-theme="vibrant"><span class="dot" style="background:linear-gradient(135deg,#4f46e5,#ec4899,#f59e0b)"></span>Aurora Pop</button>
              <button type="button" class="palette-pill" data-home-theme="ocean"><span class="dot" style="background:linear-gradient(135deg,#0284c7,#06b6d4)"></span>Ocean Glow</button>
              <button type="button" class="palette-pill" data-home-theme="emerald"><span class="dot" style="background:linear-gradient(135deg,#0f766e,#22c55e)"></span>Emerald</button>
              <button type="button" class="palette-pill" data-home-theme="violet"><span class="dot" style="background:linear-gradient(135deg,#7c3aed,#ec4899)"></span>Neon Violet</button>
              <button type="button" class="palette-pill" data-home-theme="amber"><span class="dot" style="background:linear-gradient(135deg,#c2410c,#f59e0b)"></span>Sunset</button>
              <button type="button" class="palette-pill" data-home-theme="crimson"><span class="dot" style="background:linear-gradient(135deg,#8b1e28,#e11d48)"></span>Crimson</button>
            </div>
          </div>

          <div class="kpi-grid">
            <div class="kpi-card kpi-c1">
              <div>
                <div class="kpi-label">Total Skills</div>
                <div class="kpi-value" id="kpiTotal">0</div>
                <div class="kpi-sub" id="kpiActive">0 in progress</div>
              </div>
              <div class="ring-wrap">
                <svg viewBox="0 0 54 54"><circle class="ring-bg" cx="27" cy="27" r="21"/><circle class="ring-fg" id="ringActive" cx="27" cy="27" r="21" stroke-dasharray="132" stroke-dashoffset="132"/></svg>
                <div class="ring-txt" id="ringActiveTxt">0%</div>
              </div>
            </div>

            <div class="kpi-card kpi-c2">
              <div>
                <div class="kpi-label">Mastered</div>
                <div class="kpi-value" id="kpiMastered">0</div>
                <div class="kpi-sub">85%+ proficiency</div>
              </div>
              <div class="ring-wrap">
                <svg viewBox="0 0 54 54"><circle class="ring-bg" cx="27" cy="27" r="21"/><circle class="ring-fg" id="ringMastered" cx="27" cy="27" r="21" stroke-dasharray="132" stroke-dashoffset="132"/></svg>
                <div class="ring-txt" id="ringMasteredTxt">0%</div>
              </div>
            </div>

            <div class="kpi-card kpi-c3">
              <div>
                <div class="kpi-label">Practice Hours</div>
                <div class="kpi-value" id="kpiHours">0h</div>
                <div class="kpi-sub" id="kpiSessions">0 logged sessions</div>
              </div>
              <div class="ring-wrap">
                <svg viewBox="0 0 54 54"><circle class="ring-bg" cx="27" cy="27" r="21"/><circle class="ring-fg" id="ringGoal" cx="27" cy="27" r="21" stroke-dasharray="132" stroke-dashoffset="132"/></svg>
                <div class="ring-txt" id="ringGoalTxt">0%</div>
              </div>
            </div>

            <div class="kpi-card kpi-c4">
              <div>
                <div class="kpi-label">Avg Growth</div>
                <div class="kpi-value" id="kpiAvg">0%</div>
                <div class="kpi-sub" id="kpiXpTotal">0 total XP</div>
              </div>
              <div class="ring-wrap">
                <svg viewBox="0 0 54 54"><circle class="ring-bg" cx="27" cy="27" r="21"/><circle class="ring-fg" id="ringAvg" cx="27" cy="27" r="21" stroke-dasharray="132" stroke-dashoffset="132"/></svg>
                <div class="ring-txt" id="ringAvgTxt">0%</div>
              </div>
            </div>
          </div>

          <div class="ach-strip" id="achievementsStrip"></div>

          <div class="grid-2">
            <div class="panel">
              <div class="panel-header">
                <div class="panel-title">Category Progress Overview</div>
                <span style="font-size:12px; color:var(--muted);">Hours &amp; avg mastery</span>
              </div>
              <div class="bar-list" id="dashboardCategories"></div>
            </div>

            <div class="panel">
              <div class="panel-header">
                <div class="panel-title">Recent Practice Logs</div>
                <button class="btn btn-sm" data-jump="track">Open Timer</button>
              </div>
              <div class="log-list" id="dashboardLogs"></div>
            </div>
          </div>

          <div class="panel">
            <div class="panel-header">
              <div class="panel-title">Spotlight Skills</div>
              <button class="btn btn-sm" data-jump="skills">Manage All →</button>
            </div>
            <div class="skills-grid" id="dashboardSkillsPreview"></div>
          </div>
        </section>

        <!-- VIEW 2: Skills Manager -->
        <section class="view" id="view-skills">
          <div class="panel" style="margin-bottom: 16px;">
            <div class="panel-header">
              <div class="panel-title">Filter, Sort &amp; View Layout</div>
              <div style="display:flex; gap:8px; align-items:center;">
                <div class="seg-control">
                  <button class="seg-btn active" id="btnViewGrid" type="button">Grid</button>
                  <button class="seg-btn" id="btnViewTable" type="button">Table</button>
                </div>
                <button class="btn btn-sm" id="btnResetFilters" type="button">Reset</button>
              </div>
            </div>
            <div class="chip-row" id="categoryChips"></div>
            <div class="filter-bar">
              <input type="text" id="filterSearch" placeholder="Search skill name, category, level, notes..." />
              <select id="filterCategory"><option value="All">All Categories</option></select>
              <select id="filterStatus">
                <option value="All">All Statuses</option>
                <option value="In Progress">In Progress</option>
                <option value="Mastered">Mastered</option>
                <option value="Planned">Planned</option>
                <option value="Paused">Paused</option>
              </select>
              <select id="filterLevel">
                <option value="All">All Levels</option>
                <option value="Beginner">Beginner</option>
                <option value="Intermediate">Intermediate</option>
                <option value="Advanced">Advanced</option>
                <option value="Expert">Expert</option>
              </select>
              <select id="filterSort">
                <option value="recent">Sort: Recent</option>
                <option value="progress">Sort: Progress</option>
                <option value="hours">Sort: Hours</option>
                <option value="name">Sort: A–Z</option>
              </select>
            </div>
          </div>

          <div id="skillsContainer"></div>
        </section>

        <!-- VIEW 3: Focus Studio -->
        <section class="view" id="view-track">
          <div class="grid-2">
            <div class="panel">
              <div class="panel-header"><div class="panel-title">Focus Timer &amp; Session Logger</div></div>

              <div class="timer-box">
                <div class="timer-presets">
                  <button type="button" class="chip active" data-preset="stopwatch">Stopwatch</button>
                  <button type="button" class="chip" data-preset="1500">25m Pomodoro</button>
                  <button type="button" class="chip" data-preset="3000">50m Deep Work</button>
                  <button type="button" class="chip" data-preset="900">15m Sprint</button>
                </div>
                <div class="timer-display" id="timerDisplay">00:00:00</div>
                <div class="timer-btns">
                  <button type="button" class="btn btn-primary btn-sm" id="btnTimerStart">▶ Start</button>
                  <button type="button" class="btn btn-sm" id="btnTimerPause">⏸ Pause</button>
                  <button type="button" class="btn btn-sm" id="btnTimerApply">⬇ Apply to Form</button>
                  <button type="button" class="btn btn-sm" id="btnTimerReset">↺ Reset</button>
                </div>
              </div>

              <form id="trackForm" class="form-grid">
                <div class="field form-full">
                  <label for="trackSkillId">Target Skill</label>
                  <select id="trackSkillId" required></select>
                </div>
                <div class="field">
                  <label for="trackHours">Hours Practiced</label>
                  <input type="number" id="trackHours" min="0.1" max="100" step="0.1" value="1.0" required />
                </div>
                <div class="field">
                  <label for="trackLevel">Update Level (optional)</label>
                  <select id="trackLevel">
                    <option value="">Keep current</option>
                    <option value="Beginner">Beginner</option>
                    <option value="Intermediate">Intermediate</option>
                    <option value="Advanced">Advanced</option>
                    <option value="Expert">Expert</option>
                  </select>
                </div>
                <div class="field form-full">
                  <label for="trackProgress">Override Progress % (blank = auto-calculate)</label>
                  <input type="number" id="trackProgress" min="0" max="100" placeholder="Auto-calculated from target hours" />
                </div>
                <div class="field form-full">
                  <label for="trackNote">Session Notes / Milestone</label>
                  <textarea id="trackNote" rows="2" placeholder="What did you practice or build?"></textarea>
                </div>
                <div class="form-full">
                  <button type="submit" class="btn btn-primary">⏱️ Record Practice Session (+XP)</button>
                </div>
              </form>
            </div>

            <div class="panel">
              <div class="panel-header"><div class="panel-title">Practice Timeline</div></div>
              <div class="log-list" id="fullLogsList" style="max-height:540px;"></div>
            </div>
          </div>
        </section>

        <!-- VIEW 4: Analytics -->
        <section class="view" id="view-analytics">
          <div class="grid-2">
            <div class="panel">
              <div class="panel-header"><div class="panel-title">Status Breakdown (Donut)</div></div>
              <div class="donut-wrap" id="analyticsDonut"></div>
            </div>
            <div class="panel">
              <div class="panel-header"><div class="panel-title">Top Performing Skills</div></div>
              <div class="bar-list" id="analyticsTopSkills"></div>
            </div>
          </div>

          <div class="grid-2">
            <div class="panel">
              <div class="panel-header"><div class="panel-title">Proficiency Level Spread</div></div>
              <div class="bar-list" id="analyticsLevels"></div>
            </div>
            <div class="panel">
              <div class="panel-header"><div class="panel-title">Category Breakdown Summary</div></div>
              <div class="bar-list" id="analyticsCategories"></div>
            </div>
          </div>
        </section>

        <!-- VIEW 5: Theme & Export -->
        <section class="view" id="view-settings">
          <div class="grid-2">
            <div class="panel">
              <div class="panel-header"><div class="panel-title">Studio Appearance &amp; Personalization</div></div>
              <form id="settingsForm" class="form-grid">
                <div class="field">
                  <label for="setWorkspaceName">Studio Title</label>
                  <input type="text" id="setWorkspaceName" required />
                </div>
                <div class="field">
                  <label for="setUserName">Your Name</label>
                  <input type="text" id="setUserName" required />
                </div>
                <div class="field form-full">
                  <label for="setTagline">Personal Motto / Tagline</label>
                  <input type="text" id="setTagline" placeholder="Your growth mantra..." />
                </div>
                <div class="field">
                  <label for="setWeeklyGoal">Weekly Hours Goal</label>
                  <input type="number" id="setWeeklyGoal" min="1" max="500" step="1" required />
                </div>
                <div class="field">
                  <label for="setMode">Color Mode</label>
                  <select id="setMode">
                    <option value="light">Light Mode</option>
                    <option value="dark">Dark Mode</option>
                  </select>
                </div>
                <div class="field">
                  <label for="setBgStyle">Backdrop Style</label>
                  <select id="setBgStyle">
                    <option value="aurora">Soft Aurora Glow</option>
                    <option value="dots">Studio Dot Grid</option>
                    <option value="solid">Clean Solid</option>
                  </select>
                </div>
                <div class="field">
                  <label for="setFontStyle">Typography</label>
                  <select id="setFontStyle">
                    <option value="sans">Modern Sans</option>
                    <option value="serif">Editorial Serif</option>
                    <option value="mono">Developer Mono</option>
                  </select>
                </div>
                <div class="field">
                  <label for="setDensity">Interface Density</label>
                  <select id="setDensity">
                    <option value="comfortable">Comfortable</option>
                    <option value="compact">Compact</option>
                  </select>
                </div>
                <div class="field">
                  <label for="setRadius">Window Corner Style</label>
                  <select id="setRadius">
                    <option value="rounded">Rounded (Modern)</option>
                    <option value="sharp">Crisp (Sharp)</option>
                  </select>
                </div>
                <div class="field form-full">
                  <label>Accent Theme Preset (or pick custom below)</label>
                  <div class="swatch-row" id="themeSwatches">
                    <button type="button" class="swatch" data-theme="vibrant"><span class="dot" style="background:linear-gradient(135deg,#4f46e5,#ec4899)"></span>Aurora Pop</button>
                    <button type="button" class="swatch" data-theme="crimson"><span class="dot" style="background:#8b1e28"></span>Crimson</button>
                    <button type="button" class="swatch" data-theme="indigo"><span class="dot" style="background:#4338ca"></span>Indigo</button>
                    <button type="button" class="swatch" data-theme="emerald"><span class="dot" style="background:#0f766e"></span>Emerald</button>
                    <button type="button" class="swatch" data-theme="violet"><span class="dot" style="background:#7c3aed"></span>Violet</button>
                    <button type="button" class="swatch" data-theme="ocean"><span class="dot" style="background:#0284c7"></span>Ocean</button>
                  </div>
                </div>
                <div class="field form-full">
                  <label for="setCustomColor">Custom Brand Color (optional)</label>
                  <div style="display:flex; gap:10px; align-items:center;">
                    <input type="color" id="setCustomColor" value="#8b1e28" style="width:68px;" />
                    <button type="button" class="btn btn-sm" id="btnUseCustomColor">Use Custom Color</button>
                  </div>
                </div>
                <div class="form-full">
                  <button type="submit" class="btn btn-primary">💾 Apply &amp; Save Studio Preferences</button>
                </div>
              </form>
            </div>

            <div class="panel">
              <div class="panel-header"><div class="panel-title">Reports, Backup &amp; Reset</div></div>
              <p style="font-size:13px; color:var(--muted); margin-bottom:16px;">
                All data persists automatically in <code>skills_data.json</code>. Export reports anytime:
              </p>
              <div style="display:flex; flex-direction:column; gap:10px;">
                <a class="btn" href="/api/export/csv">📄 Download Skills Report (CSV)</a>
                <a class="btn" href="/api/export/json">🗂️ Download Full Backup (JSON)</a>
                <button class="btn btn-primary" type="button" id="btnPrintPdf2">🖨️ Print / Save Report as PDF</button>
                <hr style="border:none; border-top:1px solid var(--border); margin:6px 0;" />
                <button class="btn btn-danger" type="button" id="btnResetDemo">↺ Restore Sample Data</button>
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  </div>

  <!-- Add / Edit Skill Modal -->
  <div class="modal-backdrop" id="skillModal">
    <div class="modal">
      <div class="modal-head">
        <h2 id="modalTitle" style="font-size:18px; font-weight:800;">Add New Skill</h2>
        <button class="btn btn-sm" type="button" id="btnCloseModal">✕</button>
      </div>
      <form id="skillForm" class="form-grid">
        <input type="hidden" id="editSkillId" />
        <div class="field form-full">
          <label for="skillName">Skill Name</label>
          <input type="text" id="skillName" placeholder="e.g., Python Flask, SQL, Public Speaking" required />
        </div>
        <div class="field">
          <label for="skillCategory">Category</label>
          <input type="text" id="skillCategory" placeholder="e.g., Programming, Design" required />
        </div>
        <div class="field">
          <label for="skillLevel">Proficiency Level</label>
          <select id="skillLevel">
            <option value="Beginner">Beginner</option>
            <option value="Intermediate">Intermediate</option>
            <option value="Advanced">Advanced</option>
            <option value="Expert">Expert</option>
          </select>
        </div>
        <div class="field">
          <label for="skillProgress">Progress (%)</label>
          <input type="number" id="skillProgress" min="0" max="100" value="15" required />
        </div>
        <div class="field">
          <label for="skillStatus">Status</label>
          <select id="skillStatus">
            <option value="In Progress">In Progress</option>
            <option value="Planned">Planned</option>
            <option value="Mastered">Mastered</option>
            <option value="Paused">Paused</option>
          </select>
        </div>
        <div class="field">
          <label for="skillHours">Hours Practiced</label>
          <input type="number" id="skillHours" min="0" step="0.5" value="2" required />
        </div>
        <div class="field">
          <label for="skillTarget">Target Hours</label>
          <input type="number" id="skillTarget" min="1" step="1" value="25" required />
        </div>
        <div class="field form-full">
          <label for="skillNotes">Notes / Learning Goal</label>
          <textarea id="skillNotes" rows="3" placeholder="Milestones, resources, or goals..."></textarea>
        </div>
        <div class="form-full" style="display:flex; justify-content:flex-end; gap:8px;">
          <button type="button" class="btn" id="btnCancelModal">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Skill</button>
        </div>
      </form>
    </div>
  </div>

  <div class="toast" id="toast"></div>

  <script>
    const state = {
      skills: [],
      allSkills: [],
      logs: [],
      settings: {
        user_name: "Ravi",
        workspace_name: "SkillForge Studio",
        tagline: "Craft mastery one focused session at a time.",
        weekly_goal_hours: 12,
        theme: "vibrant",
        custom_color: "#4f46e5",
        mode: "light",
        density: "comfortable",
        radius: "rounded",
        bg_style: "aurora",
        font_style: "sans"
      },
      analytics: null,
      selectedTheme: "vibrant",
      layoutMode: "grid",
      timerMode: "stopwatch",
      timerSeconds: 0,
      timerElapsed: 0,
      timerHandle: null
    };

    const viewTitles = {
      dashboard: ["Overview", "Real-time view of your skill growth, XP progress, and recent focus sessions."],
      skills: ["Skills Manager", "Add, update, delete, filter, and sort skills in Grid or Table layout."],
      track: ["Focus Studio", "Use Pomodoro presets or the stopwatch to record hours and earn XP."],
      analytics: ["Summary Analytics", "Interactive visual breakdown of statuses, proficiency levels, and categories."],
      settings: ["Theme & Export", "Customize colors, backdrop, fonts, density, and export reports."]
    };

    function showToast(message) {
      const toast = document.getElementById("toast");
      toast.textContent = message;
      toast.classList.add("show");
      setTimeout(() => toast.classList.remove("show"), 2600);
    }

    function launchConfetti() {
      const palette = ["#f59e0b", "#10b981", "#6366f1", "#ec4899", "#38bdf8", "#8b1e28"];
      for (let i = 0; i < 36; i++) {
        const dot = document.createElement("div");
        dot.className = "confetti-piece";
        dot.style.left = `${15 + Math.random() * 70}vw`;
        dot.style.top = `${10 + Math.random() * 25}vh`;
        dot.style.background = palette[i % palette.length];
        dot.style.animationDelay = `${Math.random() * 0.25}s`;
        document.body.appendChild(dot);
        setTimeout(() => dot.remove(), 1700);
      }
    }

    function escapeHtml(text) {
      const div = document.createElement("div");
      div.textContent = text == null ? "" : String(text);
      return div.innerHTML;
    }

    function statusBadgeClass(status) {
      if (status === "Mastered") return "badge badge-mastered";
      if (status === "Paused") return "badge badge-paused";
      if (status === "Planned") return "badge badge-planned";
      return "badge badge-progress";
    }

    function setRing(circleId, textId, pct) {
      const clamped = Math.max(0, Math.min(100, Math.round(pct)));
      const circ = 2 * Math.PI * 21;
      const offset = circ - (clamped / 100) * circ;
      const circle = document.getElementById(circleId);
      circle.style.strokeDasharray = circ.toFixed(1);
      circle.style.strokeDashoffset = offset.toFixed(1);
      document.getElementById(textId).textContent = `${clamped}%`;
    }

    function applyAccentVariables(theme, customHex) {
      const root = document.documentElement;
      if (theme === "custom" && customHex) {
        root.style.setProperty("--accent", customHex);
        root.style.setProperty("--accent-2", customHex);
        root.style.setProperty("--accent-soft", `${customHex}22`);
      } else {
        root.style.removeProperty("--accent");
        root.style.removeProperty("--accent-2");
        root.style.removeProperty("--accent-soft");
      }
    }

    function switchView(viewName) {
      document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
      document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
      document.getElementById(`view-${viewName}`).classList.add("active");
      document.querySelector(`.nav-btn[data-view="${viewName}"]`).classList.add("active");
      const [title, sub] = viewTitles[viewName] || viewTitles.dashboard;
      document.getElementById("pageTitle").textContent = title;
      document.getElementById("pageSubtitle").textContent = sub;
    }

    async function api(url, options = {}) {
      const res = await fetch(url, { headers: { "Content-Type": "application/json" }, ...options });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Request failed");
      return data;
    }

    async function loadState() {
      const params = new URLSearchParams({
        search: document.getElementById("filterSearch").value,
        category: document.getElementById("filterCategory").value,
        status: document.getElementById("filterStatus").value,
        level: document.getElementById("filterLevel").value,
        sort: document.getElementById("filterSort").value
      });
      const data = await api(`/api/state?${params.toString()}`);
      state.skills = data.skills;
      state.allSkills = data.all_skills;
      state.logs = data.logs;
      state.settings = data.settings;
      state.analytics = data.analytics;
      applySettingsUI();
      renderAll();
    }

    function applySettingsUI() {
      const s = state.settings;
      document.body.setAttribute("data-theme", s.theme || "vibrant");
      document.body.setAttribute("data-mode", s.mode || "light");
      document.body.setAttribute("data-density", s.density || "comfortable");
      document.body.setAttribute("data-radius", s.radius || "rounded");
      document.body.setAttribute("data-bg", s.bg_style || "aurora");
      document.body.setAttribute("data-font", s.font_style || "sans");
      state.selectedTheme = s.theme || "vibrant";
      applyAccentVariables(state.selectedTheme, s.custom_color);

      const uname = s.user_name || "Ravi";
      const initials = uname.split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0].toUpperCase()).join("") || "R";
      document.getElementById("topWorkspaceName").textContent = s.workspace_name || "SkillForge Studio";
      document.getElementById("topUserName").textContent = uname;
      document.getElementById("userInitials").textContent = initials;
      document.getElementById("btnQuickMode").textContent = s.mode === "dark" ? "☀️" : "🌙";
      document.getElementById("heroGreeting").textContent = `Welcome back, ${uname}`;
      document.getElementById("heroTagline").textContent = s.tagline || "Craft mastery one focused session at a time.";

      document.getElementById("setWorkspaceName").value = s.workspace_name || "SkillForge Studio";
      document.getElementById("setUserName").value = uname;
      document.getElementById("setTagline").value = s.tagline || "";
      document.getElementById("setWeeklyGoal").value = s.weekly_goal_hours || 12;
      document.getElementById("setMode").value = s.mode || "light";
      document.getElementById("setBgStyle").value = s.bg_style || "aurora";
      document.getElementById("setFontStyle").value = s.font_style || "sans";
      document.getElementById("setDensity").value = s.density || "comfortable";
      document.getElementById("setRadius").value = s.radius || "rounded";
      document.getElementById("setCustomColor").value = s.custom_color || "#4f46e5";

      document.querySelectorAll("#themeSwatches .swatch").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.theme === state.selectedTheme);
      });
      document.querySelectorAll("#homePalettePills .palette-pill").forEach(btn => {
        btn.classList.toggle("active", btn.dataset.homeTheme === state.selectedTheme);
      });

      const a = state.analytics;
      if (a) {
        const goal = Math.max(1, Number(s.weekly_goal_hours || 12));
        const pct = Math.min(100, Math.round((a.total_hours / goal) * 100));
        document.getElementById("sidebarGoalText").textContent = `${a.total_hours}h / ${goal}h`;
        document.getElementById("sidebarGoalBar").style.width = `${pct}%`;
        document.getElementById("xpLevelBadge").textContent = `Level ${a.xp_level}`;
        document.getElementById("xpRankTitle").textContent = a.rank_title;
        document.getElementById("xpBar").style.width = `${a.xp_pct}%`;
        document.getElementById("xpSubText").textContent = `${a.xp_in_level} / 1000 XP to Level ${a.xp_level + 1}`;
        document.getElementById("streakPill").textContent = `🔥 ${a.streak_days}d Streak`;
      }
    }

    const categoryAccentPalette = ["#4f46e5", "#ec4899", "#059669", "#d97706", "#0284c7", "#7c3aed"];
    function categoryAccent(cat) {
      let hash = 0;
      const str = String(cat || "General");
      for (let i = 0; i < str.length; i++) hash = (hash * 31 + str.charCodeAt(i)) | 0;
      return categoryAccentPalette[Math.abs(hash) % categoryAccentPalette.length];
    }

    function renderSkillCard(skill) {
      const cardColor = categoryAccent(skill.category);
      return `
        <article class="skill-card" style="--card-accent:${cardColor}">
          <div class="skill-top">
            <div>
              <div class="skill-name">${escapeHtml(skill.name)}</div>
              <div class="skill-cat">${escapeHtml(skill.category)} • ${escapeHtml(skill.level)}</div>
            </div>
            <span class="${statusBadgeClass(skill.status)}">${escapeHtml(skill.status)}</span>
          </div>
          <div>
            <div class="skill-meta" style="margin-bottom:6px;">
              <span>Progress: <strong>${skill.progress}%</strong></span>
              <span>${skill.hours_practiced}h / ${skill.target_hours}h</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill" style="width:${skill.progress}%"></div>
            </div>
          </div>
          <div class="skill-notes">${escapeHtml(skill.notes || "No notes added yet.")}</div>
          <div class="skill-actions">
            <button class="btn btn-sm" onclick="quickTrack('${skill.id}')">＋1h Log</button>
            <button class="btn btn-sm" onclick="openEditModal('${skill.id}')">Edit</button>
            <button class="btn btn-sm btn-danger" onclick="removeSkill('${skill.id}')">Delete</button>
          </div>
        </article>
      `;
    }

    function renderSkillsTable(skills) {
      if (!skills.length) return `<div class="empty-state">No skills match the selected filters.</div>`;
      return `
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Skill</th><th>Category</th><th>Level</th><th>Status</th><th>Progress</th><th>Hours</th><th>Actions</th></tr>
            </thead>
            <tbody>
              ${skills.map(s => `
                <tr>
                  <td><strong>${escapeHtml(s.name)}</strong><div style="font-size:11px; color:var(--muted);">${escapeHtml(s.notes || "")}</div></td>
                  <td>${escapeHtml(s.category)}</td>
                  <td>${escapeHtml(s.level)}</td>
                  <td><span class="${statusBadgeClass(s.status)}">${escapeHtml(s.status)}</span></td>
                  <td style="min-width:130px;">
                    <div style="display:flex; align-items:center; gap:8px;">
                      <div class="progress-track" style="flex:1;"><div class="progress-fill" style="width:${s.progress}%"></div></div>
                      <span style="font-size:12px; font-weight:700;">${s.progress}%</span>
                    </div>
                  </td>
                  <td>${s.hours_practiced}h / ${s.target_hours}h</td>
                  <td style="white-space:nowrap;">
                    <button class="btn btn-sm" onclick="quickTrack('${s.id}')">＋1h</button>
                    <button class="btn btn-sm" onclick="openEditModal('${s.id}')">Edit</button>
                    <button class="btn btn-sm btn-danger" onclick="removeSkill('${s.id}')">Delete</button>
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      `;
    }

    function renderBarRow(label, rightText, percent) {
      return `
        <div>
          <div class="bar-item-head"><span>${escapeHtml(label)}</span><span>{right}</span></div>
          <div class="progress-track"><div class="progress-fill" style="width:${Math.min(100, Math.max(0, percent))}%"></div></div>
        </div>
      `.replace("{right}", escapeHtml(rightText));
    }

    function renderLogs(logs, targetId) {
      const container = document.getElementById(targetId);
      if (!logs.length) {
        container.innerHTML = `<div class="empty-state">No practice sessions logged yet.</div>`;
        return;
      }
      container.innerHTML = logs.map(log => `
        <div class="log-item">
          <div>
            <strong>${escapeHtml(log.skill_name)}</strong> <span style="color:var(--accent); font-weight:700;">(+${log.hours}h)</span>
            <div style="font-size:12px; color:var(--muted);">${escapeHtml(log.note)}</div>
          </div>
          <span class="log-time">${escapeHtml(log.timestamp)}</span>
        </div>
      `).join("");
    }

    function renderDonut(statusCounts, total) {
      const colors = { "Mastered": "#0f7a4c", "In Progress": "#1d4ed8", "Planned": "#64748b", "Paused": "#b45309" };
      const entries = Object.entries(statusCounts);
      const denom = Math.max(1, total);
      const r = 46;
      const circ = 2 * Math.PI * r;
      let acc = 0;
      const segments = entries.map(([label, val]) => {
        const len = (val / denom) * circ;
        const seg = `<circle cx="60" cy="60" r="${r}" fill="none" stroke="${colors[label] || '#888'}" stroke-width="16" stroke-dasharray="${len.toFixed(2)} ${(circ - len).toFixed(2)}" stroke-dashoffset="${(-acc).toFixed(2)}" />`;
        acc += len;
        return seg;
      }).join("");

      const legend = entries.map(([label, val]) => `
        <div class="legend-row">
          <span><span class="legend-dot" style="background:${colors[label] || '#888'}"></span>${label}</span>
          <span>${val} (${Math.round((val / denom) * 100)}%)</span>
        </div>
      `).join("");

      document.getElementById("analyticsDonut").innerHTML = `
        <svg width="128" height="128" viewBox="0 0 120 120" style="transform:rotate(-90deg); flex-shrink:0;">
          <circle cx="60" cy="60" r="${r}" fill="none" stroke="var(--border)" stroke-width="16" />
          ${segments}
        </svg>
        <div class="donut-legend">${legend}</div>
      `;
    }

    function renderAll() {
      const a = state.analytics;
      const total = Math.max(1, a.total_skills);
      const goal = Math.max(1, Number(state.settings.weekly_goal_hours || 12));

      document.getElementById("navSkillCount").textContent = a.total_skills;
      document.getElementById("navLogCount").textContent = state.logs.length;

      document.getElementById("kpiTotal").textContent = a.total_skills;
      document.getElementById("kpiActive").textContent = `${a.in_progress_count} in progress`;
      document.getElementById("kpiMastered").textContent = a.mastered_count;
      document.getElementById("kpiHours").textContent = `${a.total_hours}h`;
      document.getElementById("kpiSessions").textContent = `${a.total_sessions} logged sessions`;
      document.getElementById("kpiAvg").textContent = `${a.avg_progress}%`;
      document.getElementById("kpiXpTotal").textContent = `${a.xp} total XP`;

      setRing("ringActive", "ringActiveTxt", (a.in_progress_count / total) * 100);
      setRing("ringMastered", "ringMasteredTxt", (a.mastered_count / total) * 100);
      setRing("ringGoal", "ringGoalTxt", Math.min(100, (a.total_hours / goal) * 100));
      setRing("ringAvg", "ringAvgTxt", a.avg_progress);

      document.getElementById("achievementsStrip").innerHTML = a.achievements.map(ach => `
        <div class="ach-item ${ach.unlocked ? 'unlocked' : ''}">
          <span class="ach-ico">${ach.icon}</span>
          <div>
            <div class="ach-title">${escapeHtml(ach.title)}</div>
            <div class="ach-desc">${escapeHtml(ach.desc)}</div>
          </div>
        </div>
      `).join("");

      const catSelect = document.getElementById("filterCategory");
      const currentCat = catSelect.value;
      const cats = [...new Set(state.allSkills.map(s => s.category))].sort();
      catSelect.innerHTML = `<option value="All">All Categories</option>` +
        cats.map(c => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
      catSelect.value = cats.includes(currentCat) ? currentCat : "All";

      document.getElementById("categoryChips").innerHTML =
        [`All`, ...cats].map(c => `
          <button type="button" class="chip ${catSelect.value === c ? 'active' : ''}" data-chip-cat="${escapeHtml(c)}">${escapeHtml(c)}</button>
        `).join("");

      const trackSelect = document.getElementById("trackSkillId");
      trackSelect.innerHTML = state.allSkills.length
        ? state.allSkills.map(s => `<option value="${s.id}">${escapeHtml(s.name)} (${s.progress}%)</option>`).join("")
        : `<option value="">Add a skill first</option>`;

      document.getElementById("dashboardCategories").innerHTML = a.categories.length
        ? a.categories.map(c => renderBarRow(`${c.category} (${c.count})`, `${c.hours}h • ${c.avg_progress}%`, c.avg_progress)).join("")
        : `<div class="empty-state">No category data yet.</div>`;

      renderLogs(state.logs.slice(0, 6), "dashboardLogs");
      renderLogs(state.logs, "fullLogsList");

      const preview = state.allSkills.slice(0, 3);
      document.getElementById("dashboardSkillsPreview").innerHTML = preview.length
        ? preview.map(renderSkillCard).join("")
        : `<div class="empty-state">Add your first skill to get started!</div>`;

      const container = document.getElementById("skillsContainer");
      if (state.layoutMode === "table") {
        container.innerHTML = renderSkillsTable(state.skills);
      } else {
        container.innerHTML = `<div class="skills-grid">${
          state.skills.length
            ? state.skills.map(renderSkillCard).join("")
            : `<div class="empty-state" style="grid-column:1/-1;">No skills match the selected filters.</div>`
        }</div>`;
      }

      renderDonut(a.status_counts, a.total_skills);

      document.getElementById("analyticsLevels").innerHTML = Object.entries(a.level_counts)
        .map(([k, v]) => renderBarRow(k, `${v} skills`, (v / total) * 100)).join("");

      document.getElementById("analyticsTopSkills").innerHTML = a.top_skills.length
        ? a.top_skills.map(s => renderBarRow(s.name, `${s.progress}% • ${s.hours_practiced}h`, s.progress)).join("")
        : `<div class="empty-state">No skills tracked yet.</div>`;

      document.getElementById("analyticsCategories").innerHTML = a.categories.length
        ? a.categories.map(c => renderBarRow(`${c.category} (${c.count} skills)`, `${c.hours}h • ${c.avg_progress}% avg`, c.avg_progress)).join("")
        : `<div class="empty-state">No category breakdown available.</div>`;
    }

    function openAddModal() {
      document.getElementById("modalTitle").textContent = "Add New Skill";
      document.getElementById("editSkillId").value = "";
      document.getElementById("skillForm").reset();
      document.getElementById("skillProgress").value = 15;
      document.getElementById("skillHours").value = 2;
      document.getElementById("skillTarget").value = 25;
      document.getElementById("skillModal").classList.add("open");
    }

    window.openEditModal = function(skillId) {
      const skill = state.allSkills.find(s => s.id === skillId);
      if (!skill) return;
      document.getElementById("modalTitle").textContent = "Update Skill";
      document.getElementById("editSkillId").value = skill.id;
      document.getElementById("skillName").value = skill.name;
      document.getElementById("skillCategory").value = skill.category;
      document.getElementById("skillLevel").value = skill.level;
      document.getElementById("skillProgress").value = skill.progress;
      document.getElementById("skillStatus").value = skill.status;
      document.getElementById("skillHours").value = skill.hours_practiced;
      document.getElementById("skillTarget").value = skill.target_hours;
      document.getElementById("skillNotes").value = skill.notes || "";
      document.getElementById("skillModal").classList.add("open");
    };

    function closeModal() {
      document.getElementById("skillModal").classList.remove("open");
    }

    window.quickTrack = async function(skillId) {
      try {
        const res = await api("/api/track", {
          method: "POST",
          body: JSON.stringify({ skill_id: skillId, hours: 1, note: "Quick +1h practice session" })
        });
        if (res.celebrate) {
          launchConfetti();
          showToast("🏆 Skill Mastered! +100 XP earned!");
        } else {
          showToast("Logged +1h (+100 XP)!");
        }
        await loadState();
      } catch (err) {
        showToast(err.message);
      }
    };

    window.removeSkill = async function(skillId) {
      if (!confirm("Delete this skill permanently?")) return;
      try {
        await api(`/api/skills/${skillId}`, { method: "DELETE" });
        showToast("Skill deleted.");
        await loadState();
      } catch (err) {
        showToast(err.message);
      }
    };

    // Timer & Pomodoro Presets
    function updateTimerText() {
      const hrs = String(Math.floor(state.timerSeconds / 3600)).padStart(2, "0");
      const mins = String(Math.floor((state.timerSeconds % 3600) / 60)).padStart(2, "0");
      const secs = String(state.timerSeconds % 60).padStart(2, "0");
      document.getElementById("timerDisplay").textContent = `${hrs}:${mins}:${secs}`;
    }

    document.querySelectorAll("[data-preset]").forEach(btn => {
      btn.addEventListener("click", () => {
        clearInterval(state.timerHandle);
        state.timerHandle = null;
        document.querySelectorAll("[data-preset]").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        const val = btn.dataset.preset;
        if (val === "stopwatch") {
          state.timerMode = "stopwatch";
          state.timerSeconds = 0;
          state.timerElapsed = 0;
        } else {
          state.timerMode = "countdown";
          state.timerSeconds = Number(val);
          state.timerElapsed = 0;
        }
        updateTimerText();
      });
    });

    document.getElementById("btnTimerStart").addEventListener("click", () => {
      if (state.timerHandle) return;
      state.timerHandle = setInterval(() => {
        if (state.timerMode === "countdown") {
          if (state.timerSeconds > 0) {
            state.timerSeconds -= 1;
            state.timerElapsed += 1;
          } else {
            clearInterval(state.timerHandle);
            state.timerHandle = null;
            launchConfetti();
            showToast("Focus session complete! Apply it to your log.");
          }
        } else {
          state.timerSeconds += 1;
          state.timerElapsed += 1;
        }
        updateTimerText();
      }, 1000);
    });

    document.getElementById("btnTimerPause").addEventListener("click", () => {
      clearInterval(state.timerHandle);
      state.timerHandle = null;
    });

    document.getElementById("btnTimerReset").addEventListener("click", () => {
      clearInterval(state.timerHandle);
      state.timerHandle = null;
      const activePreset = document.querySelector("[data-preset].active")?.dataset.preset || "stopwatch";
      state.timerSeconds = activePreset === "stopwatch" ? 0 : Number(activePreset);
      state.timerElapsed = 0;
      updateTimerText();
    });

    document.getElementById("btnTimerApply").addEventListener("click", () => {
      const hrs = Math.max(0.1, Math.round((state.timerElapsed / 3600) * 10) / 10);
      document.getElementById("trackHours").value = hrs;
      showToast(`Applied ${hrs}h from Focus Studio timer.`);
    });

    document.getElementById("btnToggleSidebar").addEventListener("click", () => {
      document.getElementById("appBody").classList.toggle("collapsed");
    });

    document.getElementById("btnJumpSettings").addEventListener("click", () => switchView("settings"));

    // Inline Edit Name on Home Banner
    document.getElementById("btnEditNameInline").addEventListener("click", () => {
      const ed = document.getElementById("inlineNameEditor");
      const inp = document.getElementById("inlineNameInput");
      inp.value = state.settings.user_name || "Ravi";
      ed.classList.add("open");
      inp.focus();
      inp.select();
    });

    document.getElementById("btnCancelInlineName").addEventListener("click", () => {
      document.getElementById("inlineNameEditor").classList.remove("open");
    });

    async function saveInlineName() {
      const newName = document.getElementById("inlineNameInput").value.trim();
      if (!newName) {
        showToast("Please enter a valid name.");
        return;
      }
      await api("/api/settings", { method: "POST", body: JSON.stringify({ user_name: newName }) });
      document.getElementById("inlineNameEditor").classList.remove("open");
      showToast(`Name updated to ${newName}!`);
      await loadState();
    }

    document.getElementById("btnSaveInlineName").addEventListener("click", saveInlineName);
    document.getElementById("inlineNameInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        saveInlineName();
      } else if (e.key === "Escape") {
        document.getElementById("inlineNameEditor").classList.remove("open");
      }
    });

    // Quick Home Color Palette Switcher
    document.getElementById("homePalettePills").addEventListener("click", async (e) => {
      const pill = e.target.closest("[data-home-theme]");
      if (!pill) return;
      const chosen = pill.dataset.homeTheme;
      await api("/api/settings", { method: "POST", body: JSON.stringify({ theme: chosen }) });
      showToast(`Home palette switched!`);
      await loadState();
    });

    document.getElementById("btnQuickMode").addEventListener("click", async () => {
      const nextMode = state.settings.mode === "dark" ? "light" : "dark";
      await api("/api/settings", { method: "POST", body: JSON.stringify({ mode: nextMode }) });
      await loadState();
    });

    document.getElementById("globalSearch").addEventListener("input", (e) => {
      document.getElementById("filterSearch").value = e.target.value;
      switchView("skills");
      loadState();
    });

    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        document.getElementById("globalSearch").focus();
      }
    });

    document.querySelectorAll(".nav-btn").forEach(btn => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });
    document.querySelectorAll("[data-jump]").forEach(btn => {
      btn.addEventListener("click", () => switchView(btn.dataset.jump));
    });

    document.getElementById("categoryChips").addEventListener("click", (e) => {
      const chip = e.target.closest("[data-chip-cat]");
      if (!chip) return;
      document.getElementById("filterCategory").value = chip.dataset.chipCat;
      loadState();
    });

    document.getElementById("btnViewGrid").addEventListener("click", () => {
      state.layoutMode = "grid";
      document.getElementById("btnViewGrid").classList.add("active");
      document.getElementById("btnViewTable").classList.remove("active");
      renderAll();
    });

    document.getElementById("btnViewTable").addEventListener("click", () => {
      state.layoutMode = "table";
      document.getElementById("btnViewTable").classList.add("active");
      document.getElementById("btnViewGrid").classList.remove("active");
      renderAll();
    });

    document.getElementById("btnOpenAdd").addEventListener("click", openAddModal);
    document.getElementById("btnOpenAddTop").addEventListener("click", openAddModal);
    document.getElementById("btnHeroAdd").addEventListener("click", openAddModal);
    document.getElementById("btnCloseModal").addEventListener("click", closeModal);
    document.getElementById("btnCancelModal").addEventListener("click", closeModal);
    document.getElementById("btnPrintPdf").addEventListener("click", () => window.print());
    document.getElementById("btnPrintPdf2").addEventListener("click", () => window.print());

    ["filterSearch", "filterCategory", "filterStatus", "filterLevel", "filterSort"].forEach(id => {
      document.getElementById(id).addEventListener("input", loadState);
    });

    document.getElementById("btnResetFilters").addEventListener("click", () => {
      document.getElementById("filterSearch").value = "";
      document.getElementById("globalSearch").value = "";
      document.getElementById("filterCategory").value = "All";
      document.getElementById("filterStatus").value = "All";
      document.getElementById("filterLevel").value = "All";
      document.getElementById("filterSort").value = "recent";
      loadState();
    });

    document.getElementById("skillForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = document.getElementById("editSkillId").value;
      const payload = {
        name: document.getElementById("skillName").value,
        category: document.getElementById("skillCategory").value,
        level: document.getElementById("skillLevel").value,
        progress: Number(document.getElementById("skillProgress").value),
        status: document.getElementById("skillStatus").value,
        hours_practiced: Number(document.getElementById("skillHours").value),
        target_hours: Number(document.getElementById("skillTarget").value),
        notes: document.getElementById("skillNotes").value
      };
      try {
        if (id) {
          await api(`/api/skills/${id}`, { method: "PUT", body: JSON.stringify(payload) });
          showToast("Skill updated!");
        } else {
          await api("/api/skills", { method: "POST", body: JSON.stringify(payload) });
          launchConfetti();
          showToast("New skill forged!");
        }
        closeModal();
        await loadState();
      } catch (err) {
        showToast(err.message);
      }
    });

    document.getElementById("trackForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        skill_id: document.getElementById("trackSkillId").value,
        hours: Number(document.getElementById("trackHours").value),
        level: document.getElementById("trackLevel").value,
        progress: document.getElementById("trackProgress").value,
        note: document.getElementById("trackNote").value
      };
      try {
        const res = await api("/api/track", { method: "POST", body: JSON.stringify(payload) });
        document.getElementById("trackNote").value = "";
        document.getElementById("trackProgress").value = "";
        if (res.celebrate) {
          launchConfetti();
          showToast("🏆 Skill Mastered! Bonus XP unlocked!");
        } else {
          showToast("Practice session recorded!");
        }
        await loadState();
      } catch (err) {
        showToast(err.message);
      }
    });

    document.querySelectorAll("#themeSwatches .swatch").forEach(btn => {
      btn.addEventListener("click", () => {
        state.selectedTheme = btn.dataset.theme;
        document.body.setAttribute("data-theme", state.selectedTheme);
        applyAccentVariables(state.selectedTheme, null);
        document.querySelectorAll("#themeSwatches .swatch").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
      });
    });

    document.getElementById("btnUseCustomColor").addEventListener("click", () => {
      const hex = document.getElementById("setCustomColor").value;
      state.selectedTheme = "custom";
      document.body.setAttribute("data-theme", "custom");
      applyAccentVariables("custom", hex);
      document.querySelectorAll("#themeSwatches .swatch").forEach(b => b.classList.remove("active"));
      showToast(`Applied custom color ${hex}`);
    });

    document.getElementById("settingsForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        workspace_name: document.getElementById("setWorkspaceName").value,
        user_name: document.getElementById("setUserName").value,
        tagline: document.getElementById("setTagline").value,
        weekly_goal_hours: Number(document.getElementById("setWeeklyGoal").value),
        theme: state.selectedTheme,
        custom_color: document.getElementById("setCustomColor").value,
        mode: document.getElementById("setMode").value,
        bg_style: document.getElementById("setBgStyle").value,
        font_style: document.getElementById("setFontStyle").value,
        density: document.getElementById("setDensity").value,
        radius: document.getElementById("setRadius").value
      };
      try {
        await api("/api/settings", { method: "POST", body: JSON.stringify(payload) });
        showToast("Studio preferences saved!");
        await loadState();
      } catch (err) {
        showToast(err.message);
      }
    });

    document.getElementById("btnResetDemo").addEventListener("click", async () => {
      if (!confirm("Restore default sample skills and logs?")) return;
      await api("/api/reset", { method: "POST" });
      showToast("Sample data restored.");
      await loadState();
    });

    loadState();
  </script>
</body>
</html>
"""


class SkillForgeHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving the SkillForge Studio UI and JSON/CSV APIs."""

    def log_message(self, format, *args):
        return

    def _send_bytes(self, status_code, content_type, body_bytes, extra_headers=None):
        self.send_response(status_code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body_bytes)))
        if extra_headers:
            for key, val in extra_headers.items():
                self.send_header(key, val)
        self.end_headers()
        self.wfile.write(body_bytes)

    def _send_json(self, status_code, payload):
        body = json.dumps(payload).encode("utf-8")
        self._send_bytes(status_code, "application/json; charset=utf-8", body)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/":
            self._send_bytes(200, "text/html; charset=utf-8", HTML_PAGE.encode("utf-8"))
            return

        data = load_data()

        if path == "/api/state":
            filtered = filter_skills(
                data["skills"],
                search=query.get("search", [""])[0],
                category=query.get("category", ["All"])[0],
                status=query.get("status", ["All"])[0],
                level=query.get("level", ["All"])[0],
                sort_by=query.get("sort", ["recent"])[0],
            )
            analytics = compute_analytics(data["skills"], data["logs"])
            self._send_json(200, {
                "skills": filtered,
                "all_skills": data["skills"],
                "logs": data["logs"],
                "settings": data["settings"],
                "analytics": analytics,
            })
            return

        if path == "/api/export/csv":
            csv_text = build_csv(data["skills"])
            self._send_bytes(
                200,
                "text/csv; charset=utf-8",
                csv_text.encode("utf-8"),
                {"Content-Disposition": 'attachment; filename="skillforge_report.csv"'},
            )
            return

        if path == "/api/export/json":
            json_text = json.dumps(data, indent=2)
            self._send_bytes(
                200,
                "application/json; charset=utf-8",
                json_text.encode("utf-8"),
                {"Content-Disposition": 'attachment; filename="skillforge_backup.json"'},
            )
            return

        self._send_json(404, {"error": "Endpoint not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        payload = self._read_json_body()
        data = load_data()

        if path == "/api/skills":
            skill, err = add_skill(data, payload)
            if err:
                self._send_json(400, {"error": err})
            else:
                self._send_json(201, {"skill": skill})
            return

        if path == "/api/track":
            result, err = log_practice(data, payload)
            if err:
                self._send_json(400, {"error": err})
            else:
                self._send_json(200, result)
            return

        if path == "/api/settings":
            settings = data["settings"]
            if "workspace_name" in payload:
                settings["workspace_name"] = str(payload["workspace_name"]).strip() or "SkillForge Studio"
            if "user_name" in payload:
                settings["user_name"] = str(payload["user_name"]).strip() or "Learner"
            if "tagline" in payload:
                settings["tagline"] = str(payload["tagline"]).strip() or DEFAULT_SETTINGS["tagline"]
            if "weekly_goal_hours" in payload:
                settings["weekly_goal_hours"] = round(
                    clamp_number(payload["weekly_goal_hours"], 1, 500, 12), 1
                )
            if payload.get("theme") in ("vibrant", "crimson", "indigo", "emerald", "violet", "amber", "ocean", "custom"):
                settings["theme"] = payload["theme"]
            if "custom_color" in payload:
                settings["custom_color"] = str(payload["custom_color"]).strip()[:7] or "#8b1e28"
            if payload.get("mode") in ("light", "dark"):
                settings["mode"] = payload["mode"]
            if payload.get("bg_style") in ("aurora", "dots", "solid"):
                settings["bg_style"] = payload["bg_style"]
            if payload.get("font_style") in ("sans", "serif", "mono"):
                settings["font_style"] = payload["font_style"]
            if payload.get("density") in ("comfortable", "compact"):
                settings["density"] = payload["density"]
            if payload.get("radius") in ("rounded", "sharp"):
                settings["radius"] = payload["radius"]
            save_data(data)
            self._send_json(200, {"settings": settings})
            return

        if path == "/api/reset":
            fresh = build_default_data()
            save_data(fresh)
            self._send_json(200, {"reset": True})
            return

        self._send_json(404, {"error": "Endpoint not found"})

    def do_PUT(self):
        path = urlparse(self.path).path
        if path.startswith("/api/skills/"):
            skill_id = path.split("/api/skills/", 1)[1]
            payload = self._read_json_body()
            data = load_data()
            skill, err = update_skill(data, skill_id, payload)
            if err:
                self._send_json(404 if err == "Skill not found." else 400, {"error": err})
            else:
                self._send_json(200, {"skill": skill})
            return

        self._send_json(404, {"error": "Endpoint not found"})

    def do_DELETE(self):
        path = urlparse(self.path).path
        if path.startswith("/api/skills/"):
            skill_id = path.split("/api/skills/", 1)[1]
            data = load_data()
            if delete_skill(data, skill_id):
                self._send_json(200, {"deleted": True})
            else:
                self._send_json(404, {"error": "Skill not found."})
            return

        self._send_json(404, {"error": "Endpoint not found"})


def find_open_port(preferred=8765):
    """Find an available localhost port starting from preferred."""
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return 0


def main():
    """Start SkillForge Studio server and open the customized UI in the default browser."""
    load_data()
    port = find_open_port(8765)
    server = ThreadingHTTPServer(("127.0.0.1", port), SkillForgeHandler)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"

    print("=" * 56)
    print("  SkillForge Studio - Personal Skill Growth Tracker")
    print(f"  Running in browser at: {url}")
    print(f"  Data stored in:        {DATA_FILE}")
    print("  Press Ctrl+C to stop the server.")
    print("=" * 56)

    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping SkillForge server...")
        server.shutdown()


if __name__ == "__main__":
    main()
