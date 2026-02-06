from main import app
for route in app.routes:
    try:
        methods = getattr(route, 'methods', 'MOUNT')
        print(f"{route.path} {methods}")
    except Exception:
        print(f"{route.path} ERROR")
