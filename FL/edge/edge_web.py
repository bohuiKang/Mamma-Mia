import os, json
from flask import Flask, request, jsonify
from edge_ORM import init_edge_db, db, Task

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///edge_system.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

init_edge_db(app)

os.makedirs("./models", exist_ok=True)


def add_task(task_type, payload=None):
    new_task = Task(
        task_type=task_type,
        payload=json.dumps(payload) if payload else None,
        status='PENDING'
    )
    db.session.add(new_task)
    db.session.commit()
    return new_task


@app.route('/update-model', methods=['POST'])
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
    task = add_task('TRAIN', payload=json.dumps(data))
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
    data = request.json
    new_task = Task(task_type='SEARCH', payload=json.dumps(data))
    db.session.add(new_task)
    db.session.commit()
    return jsonify({"status": "queued", "id": new_task.id}), 201


@app.route('/search', methods=['DELETE'])
def stop_search():
    deleted_rows = Task.query.filter_by(task_type='SEARCH').delete()
    db.session.commit()
    
    print(f"[DELETED] {deleted_rows} Search tasks removed from DB.")
    return jsonify({"message": f"Deleted {deleted_rows} search tasks"}), 200


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)