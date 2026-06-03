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
    
    # Define the 8x8 sweep runs
    runs = [
        {
            "run_id": "run_90",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_90 --n 17 --prev_json solutions/best_n17.json --window_size 8 --step 2 --timeout 15",
            "log": "logs/run_90.log",
            "err": "logs/run_90_err.log"
        },
        {
            "run_id": "run_91",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_91 --n 19 --prev_json solutions/best_n19.json --window_size 8 --step 2 --timeout 15",
            "log": "logs/run_91.log",
            "err": "logs/run_91_err.log"
        },
        {
            "run_id": "run_92",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_92 --n 20 --prev_json solutions/best_n20.json --window_size 8 --step 2 --timeout 15",
            "log": "logs/run_92.log",
            "err": "logs/run_92_err.log"
        },
        {
            "run_id": "run_93",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_93 --n 21 --prev_json solutions/best_n21.json --window_size 8 --step 2 --timeout 15",
            "log": "logs/run_93.log",
            "err": "logs/run_93_err.log"
        },
        {
            "run_id": "run_94",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_94 --n 31 --prev_json solutions/best_n31.json --window_size 8 --step 2 --timeout 15",
            "log": "logs/run_94.log",
            "err": "logs/run_94_err.log"
        },
        {
            "run_id": "run_95",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_95 --n 32 --prev_json solutions/best_n32.json --window_size 8 --step 2 --timeout 15",
            "log": "logs/run_95.log",
            "err": "logs/run_95_err.log"
        }
    ]
    
    for run in runs:
        print(f"\n================ STARTING RUN {run['run_id']} ================", flush=True)
        start_time = time.time()
        p = run_cmd(run["cmd"], run["log"], run["err"])
        p.wait()
        elapsed = time.time() - start_time
        print(f"Finished {run['run_id']} in {elapsed:.2f}s with exit code {p.returncode}.", flush=True)
        
    print("\n================ ALL 8x8 SWEEPS COMPLETED! ================", flush=True)

if __name__ == "__main__":
    main()
