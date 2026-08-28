"""V2RayN config management: backup, profile read/update, slow removal."""
import sqlite3
import json
import shutil
import os
from datetime import datetime
from pathlib import Path
from .models import V2RayProfile


def backup_db(db_path: str, backup_dir: str = "backup") -> str:
    """Copy guiNDB.db -> backup/guiNDB_YYYYMMDD_HHMMSS.db, return backup path."""
    Path(backup_dir).mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = Path(backup_dir) / f"guiNDB_{ts}.db"
    shutil.copy2(db_path, dst)
    print(f"[Backup] Created: {dst}")
    return str(dst)


def restore_backup(backup_path: str, db_path: str) -> None:
    """Restore a backup file to the original DB location."""
    if not os.path.isfile(backup_path):
        print(f"[Error] Backup not found: {backup_path}")
        return
    shutil.copy2(backup_path, db_path)
    print(f"[Restore] {backup_path} -> {db_path}")
    print("[Restore] Restart V2RayN to pick up the restored config.")


def list_backups(backup_dir: str = "backup") -> list[str]:
    """Return sorted list of backup paths (newest first)."""
    p = Path(backup_dir)
    if not p.is_dir():
        return []
    files = sorted(p.glob("guiNDB_*.db"), key=os.path.getmtime, reverse=True)
    return [str(f) for f in files]


def get_latest_backup(backup_dir: str = "backup") -> str | None:
    """Return the most recent backup path, or None."""
    backups = list_backups(backup_dir)
    return backups[0] if backups else None


def warn_if_running() -> bool:
    """Check if v2rayN.exe is running. Return True if running (with warning)."""
    try:
        import psutil
        for proc in psutil.process_iter(["name"]):
            if proc.info.get("name", "").lower() == "v2rayn.exe":
                print("[WARN] v2rayN.exe is currently running.")
                print("       Modifying DB while V2RayN is open may cause conflicts.")
                print("       Close V2RayN first, or restart after changes.\n")
                return True
    except ImportError:
        print("[INFO] psutil not installed, skip runtime check.")
    except Exception:
        pass
    return False


def get_all_profiles(db_path: str) -> list[V2RayProfile]:
    """Read all server profiles from guiNDB.db ProfileItem table."""
    conn = sqlite3.connect(db_path)
    cur = conn.execute("""
        SELECT IndexId, Remarks, Address, Port, Sni, RequestHost,
               IsSub, Subid, Network, StreamSecurity, ConfigType, CoreType
        FROM ProfileItem ORDER BY Remarks
    """)
    profiles = [V2RayProfile(*row) for row in cur.fetchall()]
    conn.close()
    return profiles


def find_target_profiles(db_path: str, keyword: str) -> list[V2RayProfile]:
    """Find profiles whose Remarks contain keyword (case-insensitive)."""
    return [p for p in get_all_profiles(db_path)
            if keyword.lower() in p.remarks.lower()]


def update_profile_address(db_path: str, profile_id: str, new_ip: str) -> bool:
    """Replace ProfileItem.address. Keeps sni/requestHost unchanged."""
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE ProfileItem SET Address=? WHERE IndexId=?",
                 (new_ip, profile_id))
    conn.commit()
    changed = conn.total_changes > 0
    conn.close()
    return changed


def get_profile_speed(db_path: str) -> dict[str, tuple[float, float]]:
    """Return {profile_id: (delay_ms, speed_mbps)} from ProfileExItem.
    Speed=0 may mean untested OR truly 0 (cannot distinguish from DB alone).
    Run V2RayN's lightning-bolt test first, then call this."""
    conn = sqlite3.connect(db_path)
    rows = conn.execute(
        "SELECT IndexId, COALESCE(Delay,0), COALESCE(Speed,0) FROM ProfileExItem"
    ).fetchall()
    conn.close()
    return {r[0]: (r[1], r[2]) for r in rows}


def save_pending_removals(
    slow_list: list[tuple[str, str, float]],
    path: str = "pending_removal.json",
) -> None:
    """Save list of (profile_id, remarks, speed_mbps) for user review."""
    data = [{"index_id": pid, "remarks": rem, "speed_mbps": spd}
            for pid, rem, spd in slow_list]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"[Pending] {len(slow_list)} candidates written to {path}")


def confirm_and_remove(db_path: str, pending_path: str = "pending_removal.json") -> None:
    """Read pending_removal.json, ask user yes/no, delete if confirmed."""
    with open(pending_path, encoding="utf-8") as f:
        items = json.load(f)
    print(f"\nThe following {len(items)} profile(s) are marked for removal:")
    for it in items:
        print(f"  - {it['remarks']} (speed: {it['speed_mbps']} MB/s)")
    ans = input("Delete these profiles? (yes/NO): ").strip().lower()
    if ans == "yes":
        conn = sqlite3.connect(db_path)
        ids = [(it["index_id"],) for it in items]
        conn.executemany("DELETE FROM ProfileItem WHERE IndexId=?", ids)
        conn.executemany("DELETE FROM ProfileExItem WHERE IndexId=?", ids)
        conn.commit()
        conn.close()
        print(f"[Removed] {len(ids)} profile(s) deleted.")
    else:
        print("[Cancelled] No profiles were deleted.")


def get_or_create_subscription(db_path: str, name: str) -> str:
    """Find subscription by Remarks, or create. Returns SubItem.Id."""
    conn = sqlite3.connect(db_path)
    cur = conn.execute("SELECT Id FROM SubItem WHERE Remarks=?", (name,))
    row = cur.fetchone()
    if row:
        conn.close()
        print(f"[Sub] Found '{name}' (Id={row[0][:8]}...)")
        return row[0]
    import uuid
    sub_id = str(uuid.uuid4())
    conn.execute("INSERT INTO SubItem (Id, Remarks, Enabled, Sort) VALUES (?, ?, 1, 0)",
                 (sub_id, name))
    conn.commit()
    conn.close()
    print(f"[Sub] Created '{name}' (Id={sub_id[:8]}...)")
    return sub_id


def remove_profiles_by_subscription(db_path: str, sub_id: str) -> int:
    """Delete all ProfileItem and ProfileExItem rows linked to sub_id. Returns count."""
    conn = sqlite3.connect(db_path)
    cur = conn.execute("DELETE FROM ProfileExItem WHERE IndexId IN "
                       "(SELECT IndexId FROM ProfileItem WHERE Subid=?)", (sub_id,))
    conn.execute("DELETE FROM ProfileItem WHERE Subid=?", (sub_id,))
    conn.commit()
    count = conn.total_changes
    conn.close()
    if count:
        print(f"[Clean] Removed {count} profiles from subscription.")
    return count


def clone_profiles_from_template(
    db_path: str,
    template_index_id: str,
    sub_id: str,
    ip_region_pairs: list[tuple[str, str]],
) -> int:
    """Clone template profile for each (ip, label) pair, linked to sub_id.
    label is a short country/region string (e.g. 'GB', 'SG', 'HK').
    Profiles are named '{label}-{i}' (e.g. 'GB-1', 'GB-2')."""
    import uuid
    conn = sqlite3.connect(db_path)
    # Dynamically read all columns to stay compatible with future V2RayN schema
    cols = [r[1] for r in conn.execute("PRAGMA table_info(ProfileItem)").fetchall()]
    template = conn.execute(
        "SELECT * FROM ProfileItem WHERE IndexId=?", (template_index_id,)
    ).fetchone()
    if not template:
        conn.close()
        raise ValueError(f"Template IndexId={template_index_id} not found")
    base = dict(zip(cols, template))

    created = 0
    for i, (ip, label) in enumerate(ip_region_pairs, 1):
        vals = base.copy()
        vals["IndexId"] = str(uuid.uuid4())
        vals["Remarks"] = f"{label}-{i}"
        vals["Address"] = ip
        vals["Subid"] = sub_id
        vals["IsSub"] = 1
        placeholders = ",".join("?" for _ in cols)
        col_str = ",".join(cols)
        conn.execute(
            f"INSERT INTO ProfileItem ({col_str}) VALUES ({placeholders})",
            [vals[c] for c in cols],
        )
        created += 1

    conn.commit()
    conn.close()
    print(f"[Clone] Created {created} profile(s) from template '{base.get('Remarks', '?')}'")
    return created
