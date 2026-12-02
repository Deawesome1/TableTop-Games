import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts'/'bestmove'

def test_help_and_invalid_action():
    r=subprocess.run([str(CLI),'--help'],capture_output=True,text=True)
    assert r.returncode==0 and '--refresh --tomorrow' in r.stdout
    r=subprocess.run([str(CLI),'--refresh','--bad'],capture_output=True,text=True)
    assert r.returncode!=0

def test_cli_refresh_and_update_preserve_config(tmp_path):
    tools=tmp_path/'bin';tools.mkdir()
    calls=tmp_path/'calls'
    docker=tools/'docker'
    docker.write_text("""#!/bin/bash
printf '%s | %s | %s | %s\\n' "$*" "${BESTMOVE_ORIGIN:-}" "${BESTMOVE_SECURE_COOKIE:-}" "${BESTMOVE_BIND:-}" >> "$CALLS"
if [[ "$*" == 'compose ps -aq bestmove' ]]; then echo test-container; fi
if [[ "$1" == inspect && "$2" == --format ]]; then printf '%s\\n' BESTMOVE_ORIGIN=https://example.test BESTMOVE_SECURE_COOKIE=1 BESTMOVE_NLP_URL= BESTMOVE_NLP_MODEL=; fi
if [[ "$*" == 'container inspect bestmove-ngrok' ]]; then exit 1; fi
exit 0
""")
    docker.chmod(0o755)
    git=tools/'git'
    git.write_text("""#!/bin/bash
echo "git $*" >> "$CALLS"
if [[ "$*" == 'branch --show-current' ]]; then echo best-move; fi
""")
    git.chmod(0o755)
    opener=tools/'xdg-open'
    opener.write_text('#!/bin/bash\necho "open $*" >> "$CALLS"\n')
    opener.chmod(0o755)
    env={k:v for k,v in os.environ.items() if not k.startswith('BESTMOVE_')}
    env.update(PATH=str(tools)+os.pathsep+env['PATH'],CALLS=str(calls))
    subprocess.run([str(CLI),'--refresh','--tomorrow'],cwd=tmp_path,env=env,check=True)
    assert 'compose exec -T bestmove python -m bestmove.daily_admin refresh --tomorrow' in calls.read_text()
    subprocess.run([str(CLI),'--refresh'],cwd=tmp_path,env=env,check=True)
    assert 'open https://example.test/#refresh' in calls.read_text()
    subprocess.run([str(CLI),'--update'],cwd=tmp_path,env=env,check=True)
    log=calls.read_text()
    assert 'git pull --ff-only origin best-move' in log
    assert 'compose up -d --wait --wait-timeout 90 --build bestmove | https://example.test | 1 | 127.0.0.1' in log
    assert 'docker volume' not in log and 'compose down' not in log

def test_install_symlink_and_no_overwrite(tmp_path):
    env={**os.environ,'HOME':str(tmp_path)}
    script=ROOT/'scripts'/'install-cli.sh'
    subprocess.run(['bash',str(script)],env=env,check=True,capture_output=True)
    dest=tmp_path/'.local'/'bin'/'bestmove'
    assert dest.is_symlink() and dest.resolve()==CLI
    subprocess.run(['bash',str(script)],env=env,check=True,capture_output=True)
    dest.unlink();dest.write_text('existing')
    assert subprocess.run(['bash',str(script)],env=env,capture_output=True).returncode!=0
    assert dest.read_text()=='existing'
