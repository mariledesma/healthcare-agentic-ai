"""macOS entry point for the approved Pilot C run. No secrets in arguments or files."""
import argparse
import os
from pathlib import Path
import pwd
import subprocess
import sys

from llm.pilot_transport import BudgetStop
from research.pilot_integrity import verify_analysis
from research.portable_pilot import OUTPUT, main as run, preflight
from research.verify_claude_canary import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve-usd", type=int, choices=[2], required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--canary", action="store_true")
    mode.add_argument("--continue-verified", action="store_true")
    mode.add_argument("--five", action="store_true")
    opts = parser.parse_args()
    if sys.platform != "darwin" or os.environ.get("PILOT_C_APPROVAL") != "pilot-c-v1:claude:USD2":
        raise SystemExit("Requires macOS and explicit pilot approval.")
    verify_analysis()
    preflight()
    folder = OUTPUT / "claude"
    if opts.canary:
        if folder.exists() or (OUTPUT / "claude_ledger").exists():
            raise SystemExit("Prior collection or reservations found. Inspect before resuming.")
    elif opts.five:
        verify(folder)
    else:
        from research.sonnet_stages import verify_five
        verify_five(folder)
    # A Python.org installation may have no default CA file. Use the system trust
    # bundle for this process only. Keep hostname and certificate verification on.
    if not Path("/etc/ssl/cert.pem").is_file():
        raise SystemExit("Missing system CA bundle.")
    os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"
    identity = pwd.getpwuid(os.getuid()).pw_name
    secret = subprocess.run(["/usr/bin/security", "find-generic-password", "-a", identity,
                             "-s", "radiology-pilot-c", "-w"], capture_output=True)
    if secret.returncode or not secret.stdout.strip():
        raise SystemExit("Pilot key unavailable or Keychain access declined.")
    key = secret.stdout.strip()
    if not key.startswith(b"sk-ant-") or not all(33 <= c <= 126 for c in key):
        raise SystemExit("Unexpected key format. Check the named Developer API key in Keychain.")
    os.environ["ANTHROPIC_API_KEY"] = key.decode("ascii")
    del key, secret
    try:
        sys.argv = ["pilot", "--provider", "claude", "--run", "--approve-usd", "2"]
        if opts.canary:
            sys.argv.append("--canary")
        if opts.canary:
            run()
        else:
            from research.sonnet_stages import collect_stage
            collect_stage(folder, opts.five)
    except BudgetStop as error:
        raise SystemExit(str(error)) from None
    finally:
        os.environ.pop("ANTHROPIC_API_KEY", None)
    if opts.canary:
        print(verify(folder))


if __name__ == "__main__":
    main()
