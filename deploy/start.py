"""Hosted portfolio demo only: seed a separate synthetic DB and launch one worker."""
import os, sys, subprocess
from pathlib import Path

secret = os.environ.get('MATHFLOW_DEMO_PASSWORD', '')
if not 16 <= len(secret) <= 128 or secret == 'mathflow-demo':
    raise SystemExit('Set MATHFLOW_DEMO_PASSWORD to a private random 16–128 character password.')
path = Path(os.environ.get('MATHFLOW_DEMO_DB_PATH', '/app/storage/mathflow_demo.db')).resolve()
if path.name != 'mathflow_demo.db':
    raise SystemExit('Only a dedicated mathflow_demo.db is allowed.')
path.parent.mkdir(parents=True, exist_ok=True)
if not path.exists():
    # Atomic rename prevents reusing a partly generated database after failed startup.
    temp = path.with_name('mathflow_demo_initializing.db')
    if temp.exists(): temp.unlink()
    subprocess.run([sys.executable, '-m', 'app.demo_data', '--output', str(temp)], check=True)
    temp.replace(path)
os.environ.update(MATHFLOW_DATABASE_URL='sqlite:///' + path.as_posix(), MATHFLOW_SERVE_UI='1', MATHFLOW_SHOWCASE='1', MATHFLOW_HOSTED_DEMO='1', MATHFLOW_CORS_ORIGINS='')
os.execv(sys.executable, [sys.executable,'-m','uvicorn','app.main:app','--host','0.0.0.0','--port',os.environ.get('PORT','10000'),'--workers','1'])
