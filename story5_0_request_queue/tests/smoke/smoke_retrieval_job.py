from __future__ import annotations
import subprocess, sys, uuid

def run(cmd: list[str]) -> None:
    print(">>", " ".join(cmd))
    subprocess.check_call(cmd)

def main():
    job_id = "r_" + uuid.uuid4().hex[:8]
    py = [sys.executable]
    run(py + ["-m", "story5_0_request_queue.worker.run_once",
              "--kind", "retrieval",
              "--out_root", "outputs/request_queue",
              "--enqueue",
              "--job_id", job_id,
              "--done_root", "outputs/queue/done",
              "--top_k", "3"])
    print("OK", job_id)

if __name__ == "__main__":
    main()
