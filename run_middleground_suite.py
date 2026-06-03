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
    
    # Define our runs
    runs = [
        # --- PHASE 10: Symmetric Reflection & Local Repair ---
        {
            "run_id": "run_72_repair",
            "cmd": "python solvers/solver_symmetric_repair.py --run_id run_72 --n 17 --prev_json solutions/best_n17.json --radius 2 --timeout 60",
            "log": "logs/run_72.log",
            "err": "logs/run_72_err.log"
        },
        {
            "run_id": "run_73_repair",
            "cmd": "python solvers/solver_symmetric_repair.py --run_id run_73 --n 19 --prev_json solutions/best_n19.json --radius 2 --timeout 60",
            "log": "logs/run_73.log",
            "err": "logs/run_73_err.log"
        },
        {
            "run_id": "run_74_repair",
            "cmd": "python solvers/solver_symmetric_repair.py --run_id run_74 --n 20 --prev_json solutions/best_n20.json --radius 2 --timeout 60",
            "log": "logs/run_74.log",
            "err": "logs/run_74_err.log"
        },
        {
            "run_id": "run_75_repair",
            "cmd": "python solvers/solver_symmetric_repair.py --run_id run_75 --n 21 --prev_json solutions/best_n21.json --radius 2 --timeout 60",
            "log": "logs/run_75.log",
            "err": "logs/run_75_err.log"
        },
        
        # --- PHASE 11: Z3-Powered Local Sweep (Middleground VLNS W=6 / W=8) ---
        # Sweeping our asymmetric records to seek +1 cell improvements
        {
            "run_id": "run_80_sweep",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_80 --n 17 --prev_json solutions/best_n17.json --window_size 6 --step 1 --timeout 10",
            "log": "logs/run_80.log",
            "err": "logs/run_80_err.log"
        },
        {
            "run_id": "run_81_sweep",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_81 --n 19 --prev_json solutions/best_n19.json --window_size 6 --step 1 --timeout 10",
            "log": "logs/run_81.log",
            "err": "logs/run_81_err.log"
        },
        {
            "run_id": "run_82_sweep",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_82 --n 20 --prev_json solutions/best_n20.json --window_size 6 --step 1 --timeout 10",
            "log": "logs/run_82.log",
            "err": "logs/run_82_err.log"
        },
        {
            "run_id": "run_83_sweep",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_83 --n 21 --prev_json solutions/best_n21.json --window_size 6 --step 1 --timeout 10",
            "log": "logs/run_83.log",
            "err": "logs/run_83_err.log"
        },
        {
            "run_id": "run_84_sweep",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_84 --n 31 --prev_json solutions/best_n31.json --window_size 6 --step 2 --timeout 10",
            "log": "logs/run_84.log",
            "err": "logs/run_84_err.log"
        },
        {
            "run_id": "run_85_sweep",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_85 --n 32 --prev_json solutions/best_n32.json --window_size 6 --step 2 --timeout 10",
            "log": "logs/run_85.log",
            "err": "logs/run_85_err.log"
        }
    ]
    
    for run in runs:
        print(f"\n================ STARTING RUN {run['run_id']} ================", flush=True)
        start_time = time.time()
        p = run_cmd(run["cmd"], run["log"], run["err"])
        p.wait()
        elapsed = time.time() - start_time
        print(f"Finished {run['run_id']} in {elapsed:.2f}s with exit code {p.returncode}.", flush=True)
        
    print("\n================ ALL MIDDLEGROUND RUNS COMPLETED! ================", flush=True)

if __name__ == "__main__":
    main()
