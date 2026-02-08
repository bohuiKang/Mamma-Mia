from main import app
with open("final_routes.txt", "w", encoding="utf-8") as f:
    for route in app.routes:
        methods = str(getattr(route, 'methods', 'MOUNT'))
        f.write(f"{route.path} {methods}\n")
