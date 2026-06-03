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
    
    runs = [
        # --- Run 100: 8x8 Sweep with Step 1 on n=19 ---
        # Checks every single possible offset coordinate for W=8
        {
            "run_id": "run_100",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_100 --n 19 --prev_json solutions/best_n19.json --window_size 8 --step 1 --timeout 15",
            "log": "logs/run_100.log",
            "err": "logs/run_100_err.log"
        },
        # --- Run 101: 8x8 Sweep with Step 1 on n=20 ---
        # Checks every single possible offset coordinate for W=8
        {
            "run_id": "run_101",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_101 --n 20 --prev_json solutions/best_n20.json --window_size 8 --step 1 --timeout 15",
            "log": "logs/run_101.log",
            "err": "logs/run_101_err.log"
        },
        # --- Run 102a: Channel Slice Sweep on n=31 ---
        {
            "run_id": "run_102a",
            "cmd": "python solvers/solver_channel_sweep.py --run_id run_102a --n 31 --prev_json solutions/best_n31.json --width 4 --step 1 --timeout 20",
            "log": "logs/run_102a.log",
            "err": "logs/run_102a_err.log"
        },
        # --- Run 102b: Channel Slice Sweep on n=32 ---
        {
            "run_id": "run_102b",
            "cmd": "python solvers/solver_channel_sweep.py --run_id run_102b --n 32 --prev_json solutions/best_n32.json --width 4 --step 1 --timeout 20",
            "log": "logs/run_102b.log",
            "err": "logs/run_102b_err.log"
        },
        # --- Run 103: 10x10 Sweep with Step 3 on n=31 ---
        {
            "run_id": "run_103",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_103 --n 31 --prev_json solutions/best_n31.json --window_size 10 --step 3 --timeout 20",
            "log": "logs/run_103.log",
            "err": "logs/run_103_err.log"
        },
        # --- Run 104: 10x10 Sweep with Step 3 on n=32 ---
        {
            "run_id": "run_104_extreme",
            "cmd": "python solvers/solver_local_sweep.py --run_id run_104 --n 32 --prev_json solutions/best_n32.json --window_size 10 --step 3 --timeout 20",
            "log": "logs/run_104.log",
            "err": "logs/run_104_err.log"
        }
    ]
    
    for run in runs:
        print(f"\n================ STARTING EXTREME RUN {run['run_id']} ================", flush=True)
        start_time = time.time()
        p = run_cmd(run["cmd"], run["log"], run["err"])
        p.wait()
        elapsed = time.time() - start_time
        print(f"Finished {run['run_id']} in {elapsed:.2f}s with exit code {p.returncode}.", flush=True)
        
    print("\n================ ALL EXTREME SWEEPS COMPLETED! ================", flush=True)

if __name__ == "__main__":
    main()
