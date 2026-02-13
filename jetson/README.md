# Edge AI Worker Quickstart

This document provides instructions on how to set up and run the edge AI worker services.

## Prerequisites

- Python 3.8+
- `venv` for virtual environment management

## External Dependencies

Some functionalities, especially video recording and processing, require `ffmpeg` to be installed on your system.

### Install FFmpeg(Only for Windows)

-   **Windows**:
    1.  Download a static build from the official FFmpeg website (e.g., `https://ffmpeg.org/download.html`).
    2.  Extract the archive to a directory (e.g., `C:\ffmpeg`).
    3.  Add the `bin` directory (e.g., `C:\ffmpeg\bin`) to your system's `PATH` environment variable.
    4.  Verify the installation by opening a new command prompt and typing `ffmpeg -version`.

## 1. Setup

First, create a virtual environment and activate it.

```bash
# Navigate to the project's root directory
python -m venv venv
```

**Activate the virtual environment:**

- On Windows:
  ```bash
  .\venv\Scripts\activate
  ```
- On macOS and Linux:
  ```bash
  source venv/bin/activate
  ```

Next, install the required Python packages from the `requirements.txt` file located in the `edge` directory.

For Windows:
```bash
pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cu126
pip install -r edge/requirements.txt
```


```bash
pip install windows_requirements.txt
pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cu128
```
windows_requirements에는 cu+128로 되어 있어서 128로 설치하는 코드 첨부

For Jetson Orin Nano:
```bash
python -m pip install torch==2.8.0 torchvision==0.23.0  --index-url=https://pypi.jetson-ai-lab.io/jp6/cu126
pip install -r edge/requirements.txt
```
## 2. Running the Web Service

The core of the project is a Flask web service that manages AI tasks like model updates, training, and search.

To start the service, run the `edge_web.py` script:

```bash
cd edge
python edge_web.py
```

On a new CLI, run the `ai_worker.py` script:

```bash
cd edge
python ai_worker.py
```

The server will start and listen on `http://0.0.0.0:5000`. You can interact with the service through its API endpoints:

- `POST /update_model`: Upload a new model file.
- `POST /train`: Start a training task.
- `DELETE /train`: Stop training tasks.
- `POST /search`: Queue a search task.
- `DELETE /search`: Clear search tasks.

## 3. Using the Camera Recorder CLI

The project also includes a command-line interface for recording video from a camera and extracting clips.

### Recording

To start recording from a connected camera device, use the `record` command.

```bash
cd edge
python main_record/record_cam.py record --device /dev/video0 --cctv_id cctv01
```

- You can customize the recording parameters such as resolution, FPS, and storage options. Use `--help` to see all available arguments.

```bash
cd edge
python main_record/record_cam.py record --help
```

### Extracting Clips

To extract a video clip from the recorded footage, use the `extract` command with a specified start and end time.

```bash
cd edge
python main_record/record_cam.py extract --cctv_id cctv01 --start "2023-10-27T10:00:00" --end "2023-10-27T10:05:00" --out my_clip.mp4
```

- The start and end times should be in a format that `dateutil.parser` can understand (ISO 8601 format is recommended).
- Use `--help` for more details on the arguments.

```bash
cd edge
python main_record/record_cam.py extract --help
```
