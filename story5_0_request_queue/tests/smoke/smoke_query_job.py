from __future__ import annotations
import subprocess, sys, uuid

def run(cmd: list[str]) -> None:
    print(">>", " ".join(cmd))
    subprocess.check_call(cmd)

def main():
    job_id = "q_" + uuid.uuid4().hex[:8]
    py = [sys.executable]
    run(py + ["-m", "story5_0_request_queue.worker.run_once",
              "--kind", "query",
              "--out_root", "outputs/request_queue",
              "--enqueue",
              "--job_id", job_id,
              "--raw_text", "red jacket person"])
    # run once again should say no pending
    run(py + ["-m", "story5_0_request_queue.worker.run_once",
              "--kind", "query",
              "--out_root", "outputs/request_queue"])
    print("OK", job_id)

if __name__ == "__main__":
    main()
