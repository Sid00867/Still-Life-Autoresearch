import subprocess
import sys
import os
import time

def run_cmd(cmd, log_path, err_path):
    print(f"Executing: {cmd}", flush=True)
    print(f"Logging to {log_path}", flush=True)
    with open(log_path, "w") as out, open(err_path, "w") as err:
        p = subprocess.Popen(cmd, shell=True, stdout=out, stderr=err)
        return p

def main():
    os.makedirs("logs", exist_ok=True)
    
    # Define the runs
    runs = [
        {
            "n": 17,
            "run_id": "run_68",
            "cmd": "python solvers/solver_symmetric.py --run_id run_68 --n 17 --target_k 140 --timeout 120",
            "log": "logs/run_68.log",
            "err": "logs/run_68_err.log"
        },
        {
            "n": 19,
            "run_id": "run_69",
            "cmd": "python solvers/solver_symmetric.py --run_id run_69 --n 19 --target_k 160 --timeout 180",
            "log": "logs/run_69.log",
            "err": "logs/run_69_err.log"
        },
        {
            "n": 20,
            "run_id": "run_70",
            "cmd": "python solvers/solver_symmetric.py --run_id run_70 --n 20 --target_k 180 --timeout 180",
            "log": "logs/run_70.log",
            "err": "logs/run_70_err.log"
        },
        {
            "n": 21,
            "run_id": "run_71",
            "cmd": "python solvers/solver_symmetric.py --run_id run_71 --n 21 --target_k 200 --timeout 180",
            "log": "logs/run_71.log",
            "err": "logs/run_71_err.log"
        }
    ]
    
    active_processes = []
    
    # We will run them sequentially to avoid overloading the CPU and memory, ensuring Z3 gets full resources!
    for run in runs:
        print(f"\n--- Starting Symmetry-Enforced SMT Search for n={run['n']} ({run['run_id']}) ---", flush=True)
        start_time = time.time()
        p = run_cmd(run["cmd"], run["log"], run["err"])
        p.wait()
        elapsed = time.time() - start_time
        print(f"Finished {run['run_id']} in {elapsed:.2f}s with exit code {p.returncode}.", flush=True)
        
    print("\n--- All Symmetry-Enforced Global SMT Searches Completed! ---", flush=True)

if __name__ == "__main__":
    main()
