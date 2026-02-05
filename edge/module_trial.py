from ai_worker import fetch_unsearched_video, save_json_path
from hw_ai.federated import infer_video_realtime, RealtimeVideoInferConfig

search_target = fetch_unsearched_video()
cfg = RealtimeVideoInferConfig(weights="models/model.pt")
if search_target:
    data = infer_video_realtime(cfg, search_target.source_path)
    save_json_path(search_target, data['out_path'])