"""Link a YouTube (Google) account to Lavalink so music works even when YouTube
flags this server's IP as a bot. Run via youtube-login.bat.

What it does:
  1. Restarts Lavalink so it prints a fresh sign-in code.
  2. Shows the code and opens https://www.google.com/device.
  3. Waits for you to approve, then saves the refresh token into
     application-secrets.yml (gitignored) and restarts Lavalink with it.
After this, Lavalink stays signed in across restarts - you only do it once.
"""
import os
import re
import subprocess
import sys
import time
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "logs", "spring.log")
SECRETS = os.path.join(HERE, "application-secrets.yml")

CODE_RE = re.compile(r"go to (https://\S+) and enter code ([A-Z0-9-]+)")
TOKEN_RE = re.compile(r"Token retrieved successfully\. Store your refresh token as this can be reused\. \((\S+)\)")
FAIL_RE = re.compile(r"OAUTH INTEGRATION: (Account linking was denied|The device token has expired)")


def log_size():
    return os.path.getsize(LOG) if os.path.exists(LOG) else 0


def read_new(offset):
    if not os.path.exists(LOG):
        return "", offset
    with open(LOG, "r", encoding="utf-8", errors="replace") as f:
        f.seek(offset)
        data = f.read()
        return data, f.tell()


def lavalink_password():
    if os.path.exists(SECRETS):
        m = re.search(r'password:\s*"?([^"\n]+)"?', open(SECRETS, encoding="utf-8").read())
        if m:
            return m.group(1).strip()
    return ""


def lavalink_up():
    req = urllib.request.Request("http://127.0.0.1:2333/v4/info", headers={"Authorization": lavalink_password()})
    try:
        with urllib.request.urlopen(req, timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def restart_lavalink():
    # Stop any running Lavalink, then start a fresh minimized window like the main launcher does.
    subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | "
         "Where-Object { $_.CommandLine -like '*Lavalink.jar*' } | "
         "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"],
        capture_output=True, timeout=30)
    time.sleep(2)
    subprocess.Popen(
        ["cmd", "/c", "start", "Lavalink", "/min", "cmd", "/k", "color 07 && java -jar Lavalink.jar"],
        cwd=HERE)
    for _ in range(60):
        if lavalink_up():
            return True
        time.sleep(1)
    return False


def save_refresh_token(token):
    text = open(SECRETS, encoding="utf-8").read() if os.path.exists(SECRETS) else ""
    if re.search(r"^\s+refreshToken:", text, re.M):
        text = re.sub(r'^(\s+refreshToken:).*$', lambda m: f'{m.group(1)} "{token}"', text, count=1, flags=re.M)
    elif re.search(r"^plugins:\s*$", text, re.M):
        # Insert under the existing top-level "plugins:" (YAML can't have it twice).
        text = re.sub(r"^plugins:\s*$", f'plugins:\n  youtube:\n    oauth:\n      refreshToken: "{token}"',
                      text, count=1, flags=re.M)
    else:
        text = text.rstrip() + f'\n\nplugins:\n  youtube:\n    oauth:\n      refreshToken: "{token}"\n'
    tmp = SECRETS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, SECRETS)


def main():
    print("=" * 66)
    print("  LionBeatsGG - Link a YouTube account to the music server")
    print("=" * 66)
    print("  Use a SPARE Google account, not your personal or school one.")
    print("  (YouTube can restrict accounts used by bots.)")
    print()
    print("  Restarting Lavalink to get a fresh sign-in code... (music pauses briefly)")
    offset = log_size()
    if not restart_lavalink():
        print("  ! Lavalink did not start. Check the Lavalink window for errors.")
        return 1

    code = url = None
    deadline = time.time() + 30
    buf = ""
    while time.time() < deadline and not code:
        chunk, offset = read_new(offset)
        buf += chunk
        m = CODE_RE.search(buf)
        if m:
            url, code = m.group(1), m.group(2)
            break
        if TOKEN_RE.search(buf) or "refresh token is" in buf:
            print("  This server already has a linked account. Nothing to do.")
            return 0
        time.sleep(1)
    if not code:
        print("  ! No sign-in code appeared. An account may already be linked;")
        print("    otherwise check LionBeatsGG/lavalink/logs/spring.log.")
        return 1

    print()
    print("  1. A browser tab is opening: " + url)
    print("  2. Enter this code:")
    print()
    print("            " + code)
    print()
    print("  3. Pick the spare Google account and click Allow.")
    print()
    print("  Waiting for you to finish (up to 10 minutes)...")
    try:
        webbrowser.open(url)
    except Exception:
        pass

    deadline = time.time() + 600
    buf = ""
    while time.time() < deadline:
        chunk, offset = read_new(offset)
        buf += chunk
        m = TOKEN_RE.search(buf)
        if m:
            save_refresh_token(m.group(1))
            print()
            print("  Linked! Token saved to application-secrets.yml (never committed to git).")
            print("  Restarting Lavalink with the saved login...")
            if restart_lavalink():
                print("  Done. YouTube playback should work now - try /play in Discord.")
            else:
                print("  ! Lavalink didn't come back up. Start LionServices again.")
            return 0
        f = FAIL_RE.search(buf)
        if f:
            print("  ! " + f.group(1) + ". Run youtube-login.bat again to get a new code.")
            return 1
        time.sleep(2)
    print("  ! Timed out. Run youtube-login.bat again to get a new code.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
