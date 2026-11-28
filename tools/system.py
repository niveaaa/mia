import shutil
import subprocess
import psutil


def get_system_stats():
    mem = psutil.virtual_memory()
    disk = shutil.disk_usage("/")
    return {
        "ok": True,
        "cpu_percent": psutil.cpu_percent(interval=0.4),
        "memory_percent": mem.percent,
        "memory_used_gb": round(mem.used / (1024 ** 3), 2),
        "memory_total_gb": round(mem.total / (1024 ** 3), 2),
        "root_disk_used_percent": round(disk.used / disk.total * 100, 1),
    }


def list_processes(limit: int = 10):
    """Return top processes by resident memory, tolerating short-lived processes."""
    processes = []
    for process in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            info = process.info
            memory_info = info.get("memory_info")
            processes.append({
                "pid": info.get("pid"),
                "name": info.get("name") or "unknown",
                "memory_rss_mb": round(memory_info.rss / (1024 ** 2), 1) if memory_info else 0,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    processes.sort(key=lambda item: item["memory_rss_mb"], reverse=True)
    return {"ok": True, "processes": processes[:limit]}


def set_volume(percent: int):
    if type(percent) is not int or not 0 <= percent <= 100:
        return {"ok": False, "error": "Volume must be an integer from 0 to 100."}
    if not shutil.which("wpctl"):
        return {"ok": False, "error": "wpctl is unavailable. Install/use PipeWire tools on Fedora."}
    result = subprocess.run(
        ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{percent}%"],
        capture_output=True, text=True, timeout=5,
    )
    if result.returncode:
        return {"ok": False, "error": result.stderr.strip() or "Could not change volume."}
    return {"ok": True, "message": f"Volume set to {percent} percent."}
