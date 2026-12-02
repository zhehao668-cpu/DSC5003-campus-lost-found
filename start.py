"""Non-destructive launcher: initializes only when the database is absent."""
import webbrowser
from app.db import DB_PATH
if not DB_PATH.exists():
    from run_all import main
    main()
webbrowser.open('http://127.0.0.1:8000')
from app.web import serve
serve()
