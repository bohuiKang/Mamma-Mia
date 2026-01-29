# ... (상단 동일)

def run_once(
    queue: Optional[QueuePaths] = None,
    cfg: Optional[WorkerConfig] = None,
) -> Tuple[bool, Optional[str]]:
    queue = queue or default_queue_paths()
    cfg = cfg or WorkerConfig()
    queue.ensure()

    reap_processing(queue, cfg)

    pending = _pick_one_pending(queue)
    if pending is None:
        return False, None

    event_id = pending.name
    processing = queue.processing / event_id
    atomic_rename(pending, processing)

    state = _read_queue_state(processing)
    attempts = int(state.get("attempts", 0))

    try:
        _write_queue_state(
            processing,
            {
                "status": "processing",
                "attempts": attempts,
                "processing_started_at_ms": now_ms(),
            },
        )

        _load_meta(processing)

        # move first
        done_dir = queue.done / event_id
        atomic_rename(processing, done_dir)

        # prepare final state (merge once)
        st_final = _read_queue_state(done_dir)

        # story4-3: thumb generation (non-fatal)
        try:
            from story4_2_thumb.thumb import make_thumb
            make_thumb(done_dir, overwrite=True)
            st_final["thumb_ok"] = True
            st_final.pop("thumb_error", None)
        except Exception as te:
            print(f"[WARN] thumb generation failed (non-fatal): {type(te).__name__}: {te}")
            st_final["thumb_ok"] = False
            st_final["thumb_error"] = f"{type(te).__name__}: {te}"

        # finalize state in done/
        st_final["status"] = "done"
        st_final["attempts"] = attempts
        _write_queue_state(done_dir, st_final)

        return True, event_id

    except Exception as e:
        attempts += 1
        if isinstance(e, ValueError):
            attempts = cfg.max_attempts

        fail_state = {
            "status": "failed",
            "attempts": attempts,
            "last_error": f"{type(e).__name__}: {e}",
        }
        _write_queue_state(processing, fail_state)

        if attempts < cfg.max_attempts:
            atomic_rename(processing, queue.pending / event_id)
        else:
            atomic_rename(processing, queue.failed / event_id)

        return True, event_id