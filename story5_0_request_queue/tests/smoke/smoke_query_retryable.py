from __future__ import annotations
import subprocess, sys, uuid

def run(cmd: list[str]) -> None:
    print(">>", " ".join(cmd))
    subprocess.check_call(cmd)

def main():
    job_id = "q_retry_" + uuid.uuid4().hex[:6]
    py = [sys.executable]

    # enqueue + force retryable failure (goes back to pending, attempts=1)
    run(py + ["-m", "story5_0_request_queue.worker.run_once",
              "--kind", "query",
              "--out_root", "outputs/request_queue",
              "--enqueue",
              "--job_id", job_id,
              "--raw_text", "blue shirt person",
              "--force_fail", "retryable"])

    # run 2: should succeed and go to done
    run(py + ["-m", "story5_0_request_queue.worker.run_once",
              "--kind", "query",
              "--out_root", "outputs/request_queue"])

    print("OK", job_id)

if __name__ == "__main__":
    main()
