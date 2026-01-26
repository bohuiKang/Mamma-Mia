import os
from flask import Flask, request, jsonify

app = Flask(__name__)

os.makedirs("./models", exist_ok=True)

@app.route('/update-model', methods=['POST'])
def update_model():
    if 'model_file' not in request.files:
        return jsonify({"error": "No model file provided"}), 400
    
    file = request.files['model_file']
    file.save("./models/model.pt")

    return jsonify({
            "status": "success", 
            "message": "Model updated and flag set",
        }), 200


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)