import os, json
from flask import Flask, request, jsonify
from edge_ORM import init_edge_db, db, Task

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///edge_system.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

init_edge_db(app)

os.makedirs("./models", exist_ok=True)


def add_task(task_type, payload=None, headers=None):
    new_task = Task(
        task_type=task_type,
        payload=json.dumps(payload) if payload else None,
        headers=json.dumps(headers) if headers else None,
        status='PENDING'
    )
    db.session.add(new_task)
    db.session.commit()
    return new_task


@app.route('/update_model', methods=['POST'])
def update_model():
    if 'model_file' not in request.files:
        return jsonify({"error": "No model file provided"}), 400
    
    file = request.files['model_file']
    temp_path = "./models/temp_model.pt"
    final_path = "./models/model.pt"
    
    file.save(temp_path)  # 임시로 저장 후
    os.replace(temp_path, final_path)  # 원자적(Atomic)으로 교체

    add_task('RELOAD_MODEL')

    return jsonify({
            "status": "success", 
            "message": "Model updated and flag set",
        }), 200


@app.route('/train', methods=['POST'])
def start_train():
    data = request.json # 훈련 하이퍼파라미터 등 수신
    task = add_task('TRAIN', payload=data)
    return jsonify({"message": "Train task queued", "id": task.id}), 201


@app.route('/train', methods=['DELETE'])
def stop_train():
    # 훈련 관련 모든 태스크 삭제
    deleted_rows = Task.query.filter_by(task_type='TRAIN').delete()
    db.session.commit()
    
    print(f"[DELETED] {deleted_rows} Training tasks removed.")
    return jsonify({"message": "Training tasks cleared"}), 200


@app.route('/search', methods=['POST'])
def start_search():
    # 추후 시간이 충분할 경우 DB에 필요한 데이터만 적재하는 식으로 변환할 예정
    data = request.json # 훈련 하이퍼파라미터 등 수신
    required_fields = ['raw_text', 'cctv_id', 'search_id', 'search_start_time', 'search_end_time']
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return f"Missing required fields: {', '.join(missing_fields)}", 400
    headers = dict(request.headers)
    
    task = add_task('SEARCH', payload=data, headers=headers)
    return jsonify({"message": "Search task queued", "id": task.id}), 201


@app.route('/search', methods=['DELETE'])
def stop_search():
    deleted_rows = Task.query.filter_by(task_type='SEARCH').delete()
    db.session.commit()
    
    print(f"[DELETED] {deleted_rows} Search tasks removed from DB.")
    return jsonify({"message": f"Deleted {deleted_rows} search tasks"}), 200


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)