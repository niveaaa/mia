import shutil
import subprocess

# Deliberately allowlisted. Add applications only after testing their executable names.
ALLOWED_APPS = {
    "firefox": "firefox",
    "dolphin": "dolphin",
    "konsole": "konsole",
    "systemsettings": "systemsettings",
    "okular": "okular",
    "code": "code",
}


def open_application(application: str):
    executable = ALLOWED_APPS.get(application)
    if not executable:
        return {"ok": False, "error": "That application is not on NOVA's allowlist."}
    path = shutil.which(executable)
    if not path:
        return {"ok": False, "error": f"{executable} was not found on this system."}
    subprocess.Popen([path], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"ok": True, "message": f"Started {application}."}
