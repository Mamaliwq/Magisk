"""
Android Termux background daemon.
Ensures wake locks stay active and automatically restarts the trading engine
if the OS attempts to garbage collect the Python processes.
"""
import subprocess
import sys
import time
import os

def run_forever():
    # Attempt to hold Android Wake Lock to block CPU dormancy
    try:
        subprocess.run(["termux-wake-lock"], check=True)
        print("[APEX-DAEMON] Termux CPU Wake-Lock locked successfully.")
    except Exception as e:
        print("[APEX-DAEMON] Wake-Lock request skipped (Non-Termux environment / not installed).")

    while True:
        print("[APEX-DAEMON] Spawning active Omega trading loop...")
        try:
            # Spawn trading bot and monitor process signals
            p = subprocess.Popen([sys.executable, "auto_trader.py"])
            p.wait()
            print(f"[APEX-DAEMON] Bot process terminated with status code: {p.returncode}. Restarting in 10s...")
        except KeyboardInterrupt:
            print("[APEX-DAEMON] Shutdown signal received. Exiting background process loop.")
            break
        except Exception as e:
            print(f"[APEX-DAEMON] Execution crash encountered: {e}. Recovering process in 15 seconds...")
            time.sleep(15)
        time.sleep(10)

if __name__ == "__main__":
    run_forever()
