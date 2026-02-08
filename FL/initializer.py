from ultralytics.models import YOLO
import os

model = YOLO("yolov8n.pt")
model.save("./global_models/updated_model.pt")