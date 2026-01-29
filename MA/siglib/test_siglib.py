import torch
from transformers import pipeline

image = "https://huggingface.co/datasets/huggingface/documentation-images/resolve/main/pipeline-cat-chonk.jpeg"
candidate_labels = ["a Pallas cat", "a lion", "a Siberian tiger"]

pipeline = pipeline(task="zero-shot-image-classification", model="google/siglip2-base-patch16-224", device=0, dtype=torch.bfloat16)
results = pipeline(image, candidate_labels=candidate_labels)

# 방법 2: 보기 좋게 하나씩 출력 (추천)
for res in results:
    print(f"Label: {res['label']}, Score: {res['score']:.4f}")