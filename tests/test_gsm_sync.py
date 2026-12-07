"""Protocol, shared-history counting, retries, and offline arrival regressions."""
import base64
import json
import os
import sqlite3
import time
import uuid

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.testclient import TestClient

from app.api import gsm_sync
from app.main import app


@pytest.fixture
def sync(tmp_path, monkeypatch):
    key = "gsm2_" + base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("=")
    monkeypatch.setenv("GSM_SYNC_TOKEN", "isolated-test-token")
    monkeypatch.setenv("GSM_SYNC_KEY", key)
    monkeypatch.setenv("GSM_SYNC_DIR", str(tmp_path / "relay"))
    path = tmp_path / "gsm.db"
    monkeypatch.setenv("GSM_SHARED_DB", str(path))
    with sqlite3.connect(path) as con:
        con.executescript("""
            CREATE TABLE game_lines (id TEXT PRIMARY KEY,game_name TEXT,line_text TEXT,
                language TEXT,timestamp REAL,note_ids TEXT,last_modified REAL,
                original_game_name TEXT,game_id TEXT,created_at REAL,audio_path TEXT);
            CREATE TABLE games(id TEXT PRIMARY KEY,title_original TEXT,obs_scene_name TEXT);
            INSERT INTO games VALUES('original-game','Test VN','Test VN');
            INSERT INTO game_lines VALUES('existing','Test VN','古い','ja',900,'[]',900,
                'Test VN','original-game',900,'keep-local-audio');
        """)
    cipher = gsm_sync.Cipher(key)
    client = TestClient(app)
    client.headers["Authorization"] = "Bearer isolated-test-token"
    prefix = f"/api/sync/v2/{cipher.room}"
    return client, prefix, cipher, path


def record(identity="new", version=None, deleted=False):
    return {"kind":"line","id":identity,"version":version or [1,"pc-a"],
            "deleted":deleted,"data":None if deleted else {
                "game_name":"Test VN","line_text":"新しい","language":"ja",
                "timestamp":1000.0,"last_modified":1000.0,"note_ids":[]}}


def encrypt(cipher, document, context):
    nonce = os.urandom(12)
    aad = f"gsm-sync/v2/{cipher.room}/{context}".encode()
    return base64.b64encode(nonce+cipher.aes.encrypt(nonce,json.dumps(document).encode(),aad)).decode()


def event(cipher, rec):
    identity = uuid.uuid4().hex
    return {"id":identity,"payload":encrypt(cipher,{"protocol":2,"records":[rec]},"event:"+identity)}


def exchange(sync, changes, cursor=0):
    client,prefix,_,_ = sync
    state = client.get(prefix+"/state").json()
    return client.post(prefix+"/exchange",json={"generation":state["generation"],
        "cursor":cursor,"changes":changes,"limit":100})


def test_auth_required_even_when_ui_auth_disabled(sync):
    client,prefix,_,_ = sync
    assert client.get(prefix+"/state",headers={"Authorization":"Bearer wrong"}).status_code == 401
    assert client.get(prefix.replace(prefix.split('/')[-1],'wrong')+"/state").status_code == 404


def heartbeat(sync, **overrides):
    client, prefix, _, _ = sync
    body = {"id": "a" * 32, "name": "test-pc", "lines": 1, "pending": 0,
            "cursor": 0, "latest_id": "existing", "success": True, "error": None}
    return client.post(prefix + "/heartbeat", json={**body, **overrides})


def test_delivery_monitor_checks_actual_arrival_and_recovers(sync, monkeypatch):
    now = time.time()
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now)
    assert heartbeat(sync, latest_id="missing").json()["latest_delivered"] is False
    device = gsm_sync.device_status()["devices"][0]
    assert device["status"] == "catching_up"
    assert device["last_success"] is None
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now + 300)
    heartbeat(sync, latest_id="missing")
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now + 601)
    assert heartbeat(sync, latest_id="missing").status_code == 200
    assert gsm_sync.device_status()["devices"][0]["status"] == "needs_attention"
    _, _, cipher, _ = sync
    exchange(sync, [event(cipher, record("missing"))])
    assert heartbeat(sync, latest_id="missing", cursor=1).json()["latest_delivered"] is True
    device = gsm_sync.device_status()["devices"][0]
    assert device["status"] == "up_to_date"
    assert device["last_success"] == now + 601
    assert not device["alert"]


def test_delivery_monitor_stale_worker_queue_lag_and_legacy_devices(sync, monkeypatch):
    now = time.time()
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now)
    client, prefix, cipher, _ = sync
    client.post(prefix + "/device", json={"id": "b"*32, "name": "legacy", "platform": "Windows", "lines": 1})
    exchange(sync, [event(cipher, record())])
    assert heartbeat(sync, pending=5).status_code == 200
    d = next(d for d in gsm_sync.device_status()["devices"] if d["monitored"])
    assert d["pending"] == 5 and d["incoming"] == 1
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now + 601)
    status = gsm_sync.device_status()
    assert status["healthy"]
    assert next(d for d in status["devices"] if d["monitored"])["status"] == "offline"
    assert not next(d for d in status["devices"] if d["monitored"])["alert"]
    assert next(d for d in status["devices"] if not d["monitored"])["status"] == "not_monitored"
    assert heartbeat(sync, pending=5).status_code == 200
    assert next(d for d in gsm_sync.device_status()["devices"] if d["monitored"])["status"] == "catching_up"
    assert gsm_sync.device_status()["healthy"]
    # Continued heartbeats while the queue remains stuck still raise an alert.
    # Keep contacts fresh throughout the new ten-minute delivery window.
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now + 900)
    heartbeat(sync, pending=5)
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now + 1202)
    heartbeat(sync, pending=5)
    assert next(d for d in gsm_sync.device_status()["devices"] if d["monitored"])["status"] == "needs_attention"
    assert heartbeat(sync, pending=0, cursor=1).status_code == 200
    assert gsm_sync.device_status()["healthy"]


def test_delivery_report_validation_and_auth(sync):
    client, prefix, _, _ = sync
    assert client.post(prefix + "/heartbeat", json={}, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert heartbeat(sync, pending=-1).status_code == 400
    assert heartbeat(sync, cursor=True).status_code == 400
    assert heartbeat(sync, error="secret-containing-error").status_code == 400
    assert heartbeat(sync).status_code == 200
    assert "isolated-test-token" not in json.dumps(gsm_sync.device_status())


def test_incoming_replay_alerts_on_stall_not_continued_progress(sync, monkeypatch):
    now = time.time()
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now)
    _, _, cipher, _ = sync
    exchange(sync, [event(cipher, record("one")), event(cipher, record("two"))])
    heartbeat(sync, success=False)
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now + 601)
    heartbeat(sync, cursor=1, success=False)
    assert gsm_sync.device_status()["devices"][0]["status"] == "catching_up"
    assert gsm_sync.device_status()["healthy"]
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now + 900)
    heartbeat(sync, cursor=1, success=False)
    monkeypatch.setattr(gsm_sync.time, "time", lambda: now + 1202)
    heartbeat(sync, cursor=1, success=False)
    assert gsm_sync.device_status()["devices"][0]["status"] == "needs_attention"


def test_repeat_event_no_double_count_no_sequence_gap(sync):
    _,_,cipher,path = sync
    first = event(cipher,record())
    assert exchange(sync,[first]).json()["cursor"] == 1
    assert exchange(sync,[first]).json()["cursor"] == 1
    later = exchange(sync,[event(cipher,record('second'))],cursor=1).json()
    assert later["changes"][0]["seq"] == 2
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT count(*) FROM game_lines WHERE id='new'").fetchone()[0] == 1


def test_offline_line_uses_arrival_time_and_preserves_existing_history(sync):
    _,_,cipher,path = sync
    before=time.time()
    assert exchange(sync,[event(cipher,record())]).status_code == 200
    assert exchange(sync,[event(cipher,record('existing'))]).status_code == 200
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT timestamp,game_id FROM game_lines WHERE id='new'").fetchone() == (1000.0,'original-game')
        assert con.execute("SELECT created_at FROM game_lines WHERE id='new'").fetchone()[0]>=before
        assert con.execute("SELECT created_at,audio_path FROM game_lines WHERE id='existing'").fetchone()==(900,'keep-local-audio')


def test_versions_tombstones_and_newer_edits_converge(sync):
    _,_,cipher,path=sync
    for value in (record(),record(version=[3,'pc-b'],deleted=True),record(version=[2,'pc-a'])):
        assert exchange(sync,[event(cipher,value)]).status_code==200
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT count(*) FROM game_lines WHERE id='new'").fetchone()[0]==0
    assert exchange(sync,[event(cipher,record(version=[4,'pc-a']))]).status_code==200
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT count(*) FROM game_lines WHERE id='new'").fetchone()[0]==1


def test_bad_crypto_is_atomic_and_event_ids_are_immutable(sync):
    client,prefix,cipher,path=sync
    valid=event(cipher,record())
    bad={"id":uuid.uuid4().hex,"payload":"invalid"}
    assert exchange(sync,[valid,bad]).status_code==400
    assert client.get(prefix+'/state').json()['head']==0
    assert exchange(sync,[valid]).status_code==200
    changed={"id":valid['id'],"payload":encrypt(cipher,{"protocol":2,"records":[record('other')]},'event:'+valid['id'])}
    assert exchange(sync,[changed]).status_code==409


def test_complete_authenticated_transfer_only(sync):
    client,prefix,cipher,path=sync
    state=client.get(prefix+'/state').json()
    identity=uuid.uuid4().hex
    manifest={"id":identity,"generation":state['generation'],"base":0,"parts":2}
    assert client.post(prefix+'/snapshot/start',json=manifest).status_code==200
    assert client.post(prefix+f'/snapshot/{identity}/commit',json={}).status_code==409
    for part in range(2):
        metadata={**manifest,"part":part}
        payload=encrypt(cipher,{"protocol":2,"records":[record(f'part-{part}')],"snapshot":metadata},f'snapshot:{identity}:{part}')
        assert client.put(prefix+f'/snapshot/{identity}/{part}',json={"payload":payload}).status_code==200
    assert client.post(prefix+f'/snapshot/{identity}/commit',json={}).status_code==200
    assert client.get(prefix+'/state').json()['snapshot']['id']==identity
    assert client.get(prefix+f'/snapshot/{identity}/1').status_code==200
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT count(*) FROM game_lines WHERE id LIKE 'part-%'").fetchone()[0]==2


def test_expiry_requires_transfer_not_silent_skip(sync):
    client,prefix,cipher,_=sync
    assert exchange(sync,[event(cipher,record())]).status_code==200
    with gsm_sync._connect() as con:
        con.execute('UPDATE events SET expires=0')
    state=client.get(prefix+'/state').json()
    assert state['floor']==1
    assert exchange(sync,[],cursor=0).status_code==409


def test_history_write_failure_does_not_acknowledge_upload(sync,monkeypatch):
    client,prefix,cipher,_=sync
    value=event(cipher,record())
    def fail(records):
        raise RuntimeError('isolated failure')
    with monkeypatch.context() as patch:
        patch.setattr(gsm_sync,'_mirror',fail)
        with pytest.raises(RuntimeError):
            exchange(sync,[value])
    assert client.get(prefix+'/state').json()['head']==0
    assert exchange(sync,[value]).json()['cursor']==1


def test_copied_desktop_dirty_triggers_cannot_break_history_import(sync):
    _,_,cipher,path=sync
    with sqlite3.connect(path) as con:
        con.executescript("""CREATE TABLE sync_v2_dirty(id TEXT PRIMARY KEY);
            INSERT INTO sync_v2_dirty VALUES('existing');
            CREATE TRIGGER gsm_sync_v2_update AFTER UPDATE ON game_lines BEGIN
                INSERT OR IGNORE INTO sync_v2_dirty VALUES(NEW.id); END;""")
    assert exchange(sync,[event(cipher,record('existing'))]).status_code==200
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT COUNT(*) FROM game_lines WHERE id='existing'").fetchone()[0]==1


def test_device_registration_and_status_do_not_expose_pairing_secrets(sync):
    client,prefix,_,_=sync
    body={'id':uuid.uuid4().hex,'name':'test-pc','platform':'Windows','lines':10}
    assert client.post(prefix+'/device',json=body).status_code==200
    result=gsm_sync.device_status()
    assert result['devices'][0]['name']=='test-pc'
    assert 'token' not in json.dumps(result) and 'gsm2_' not in json.dumps(result)
    assert client.post(prefix+'/device',json={**body,'lines':-1}).status_code==400


@pytest.fixture
def matches(sync,monkeypatch):
    from app.ingest import gsm
    monkeypatch.setattr(gsm,'_load_pending_export',lambda db:None)
    monkeypatch.setattr(gsm,'_get_game_cursors',lambda db:{'old-game':1200})
    client,_,_,path=sync
    with sqlite3.connect(path) as con:
        con.executescript("""ALTER TABLE games ADD COLUMN type TEXT;
            UPDATE games SET type='Visual Novel';
            INSERT INTO games VALUES('old-game','STEINS GATE','STEINS GATE','Visual Novel');
            CREATE TABLE stats_export_state(format_key TEXT PRIMARY KEY,last_successful_export_at TEXT);
            INSERT INTO stats_export_state VALUES('tadoku_incremental','0');
            INSERT INTO game_lines VALUES('alias-skipped','STEINS GATE','日本語','ja',1100,'[]',1100,'STEINS GATE','old-game',1100,'');
            INSERT INTO game_lines VALUES('alias-pending','STEINS GATE','あいうえお','ja',1300,'[]',1300,'STEINS GATE','old-game',1300,'');""")
    monkeypatch.setenv('GSM_DB_PATH',str(path))
    return sync


def match_request(sync,target='original-game'):
    client,_,_,_=sync
    body={'name':'STEINS GATE','game_id':target}
    preview=client.post('/api/gsm/game-matches/preview',json=body)
    assert preview.status_code==200
    return {**body,'revision':preview.json()['revision']}


def test_match_merges_ids_without_recounting_skipped_lines_and_can_undo(matches):
    from app.ingest import gsm
    client,_,_,path=matches
    before=gsm.build_preview(deduplicate=False)['total_characters']
    request=match_request(matches)
    assert client.post('/api/gsm/game-matches/apply',json=request).status_code==200
    after=gsm.build_preview(deduplicate=False)
    assert after['total_characters']==before
    assert after['total_entries']==1
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT game_id FROM game_lines WHERE id='alias-pending'").fetchone()[0]=='original-game'
        assert con.execute("SELECT COUNT(*) FROM hub_skipped_lines WHERE id='alias-skipped'").fetchone()[0]==1
    assert client.post('/api/gsm/game-matches/apply',json=match_request(matches,None)).status_code==200
    assert gsm.build_preview(deduplicate=False)['total_characters']==before
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT game_id FROM game_lines WHERE id='alias-pending'").fetchone()[0]=='old-game'


def test_saved_match_applies_to_future_syncs_and_preserves_sentence_identity(matches):
    client,_,cipher,path=matches
    assert client.post('/api/gsm/game-matches/apply',json=match_request(matches)).status_code==200
    value=record('future-from-other-pc');value['data']['game_name']='STEINS GATE'
    assert exchange(matches,[event(cipher,value)]).status_code==200
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT game_id,game_name FROM game_lines WHERE id='future-from-other-pc'").fetchone()==('original-game','STEINS GATE')


def test_history_change_requires_new_preview(matches):
    client,_,cipher,_=matches
    request=match_request(matches)
    value=record('new-arrival');value['data']['game_name']='STEINS GATE'
    assert exchange(matches,[event(cipher,value)]).status_code==200
    assert client.post('/api/gsm/game-matches/apply',json=request).status_code==409


def test_pending_export_blocks_game_reassociation(matches,monkeypatch):
    from app.ingest import gsm
    client,_,_,path=matches
    request=match_request(matches)
    monkeypatch.setattr(gsm,'_load_pending_export',lambda db:{'source_refs':['unfinished']})
    assert client.post('/api/gsm/game-matches/apply',json=request).status_code==409
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT game_id FROM game_lines WHERE id='alias-pending'").fetchone()[0]=='old-game'


def test_suggestions_and_missing_game_creation(matches):
    client,_,_,_=matches
    result=client.get('/api/gsm/game-matches').json()
    alias=next(source for source in result['sources'] if source['name']=='STEINS GATE')
    assert alias['suggestions'][0]['id']=='old-game'
    created=client.post('/api/gsm/game-matches/game',json={'title':'Another game','type':'Game'})
    assert created.status_code==200
    assert client.post('/api/gsm/game-matches/game',json={'title':'Another game','type':'Game'}).status_code==409


def test_late_skip_on_original_game_still_excludes_remapped_history(matches,monkeypatch):
    from app.ingest import gsm
    client,_,_,_=matches
    assert gsm.build_preview(deduplicate=False)['total_characters']==len('あいうえお')
    assert client.post('/api/gsm/game-matches/apply',json=match_request(matches)).status_code==200
    monkeypatch.setattr(gsm,'_get_game_cursors',lambda db:{'old-game':2000})
    preview=gsm.build_preview(deduplicate=False)
    # The unchanged two-character seed line is below the Japanese minimum.
    assert preview['total_characters']==0


def source_policy(client,name,action):
    body={'name':name,'action':action}
    preview=client.post('/api/gsm/game-matches/source-preview',json=body)
    assert preview.status_code==200,preview.text
    return client.post('/api/gsm/game-matches/source-policy',json={**body,'revision':preview.json()['revision']})


def test_ignore_unnamed_source_excludes_local_and_future_history(matches):
    from app.ingest import gsm
    client,_,cipher,path=matches
    with sqlite3.connect(path) as con:
        con.execute("INSERT INTO game_lines VALUES('garbage','','ごみ','ja',1400,'[]',1400,'','',1400,'')")
    source=next(s for s in client.get('/api/gsm/game-matches').json()['sources'] if s['name']=='')
    assert 'without a game name' in source['origin'] and source['lines']==1
    assert source_policy(client,'','ignore').status_code==200
    with gsm._connect_ro(path) as con:assert 'garbage' in gsm._hub_skipped_ids(con)
    incoming=record('garbage-new');incoming['data']['game_name']=''
    assert exchange(matches,[event(cipher,incoming)]).status_code==200
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT count(*) FROM game_lines WHERE id='garbage-new'").fetchone()[0]==0
        assert con.execute("SELECT count(*) FROM game_lines WHERE id='existing'").fetchone()[0]==1
    assert source_policy(client,'','restore').status_code==200
    with gsm._connect_ro(path) as con:assert 'garbage' not in gsm._hub_skipped_ids(con)


def test_discard_source_keeps_versions_and_other_games(matches):
    client,_,cipher,path=matches
    incoming=record('bad-line');incoming['data']['game_name']='Bad source'
    change=event(cipher,incoming)
    assert exchange(matches,[change]).status_code==200
    assert source_policy(client,'Bad source','discard').status_code==200
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT count(*) FROM game_lines WHERE game_name='Bad source'").fetchone()[0]==0
        assert con.execute("SELECT count(*) FROM hub_versions WHERE id='bad-line'").fetchone()[0]==1
        assert con.execute("SELECT count(*) FROM game_lines WHERE id='existing'").fetchone()[0]==1
    assert exchange(matches,[change]).status_code==200
    later=record('bad-line',[2,'pc-a']);later['data']['game_name']='Bad source'
    assert exchange(matches,[event(cipher,later)]).status_code==200
    with sqlite3.connect(path) as con:assert con.execute("SELECT count(*) FROM game_lines WHERE id='bad-line'").fetchone()[0]==0
    source=next(s for s in client.get('/api/gsm/game-matches').json()['sources'] if s['name']=='Bad source')
    assert source['ignored'] and source['discarded'] and source['lines']==0


def test_source_policy_stale_preview_and_pending_export_blocked(matches,monkeypatch):
    from app.ingest import gsm
    client,_,_,path=matches
    body={'name':'STEINS GATE','action':'discard'}
    preview=client.post('/api/gsm/game-matches/source-preview',json=body).json()
    with sqlite3.connect(path) as con:con.execute("DELETE FROM game_lines WHERE id='alias-pending'")
    assert client.post('/api/gsm/game-matches/source-policy',json={**body,'revision':preview['revision']}).status_code==409
    monkeypatch.setattr(gsm,'_load_pending_export',lambda db:{'pending':True})
    assert source_policy(client,'STEINS GATE','ignore').status_code==409


def test_gsm_ai_is_optional_and_uses_only_stored_games(matches,monkeypatch):
    from app.media import local_ai
    client,_,_,path=matches
    monkeypatch.setenv('LOCAL_AI_CATALOG_ENABLED','false')
    assert client.post('/api/gsm/game-matches/suggestions',json={'name':'STEINS GATE'}).json()['reason']=='disabled'
    monkeypatch.setenv('LOCAL_AI_CATALOG_ENABLED','true')
    async def compare(query,kind,rows,disconnected):
        assert kind=='game' and {r['id'] for r in rows}=={'old-game','original-game'}
        assert query=='STEINS GATE'
        return {'available':True,'suggestions':[{'series_key':'old-game','display_title':'STEINS GATE','content_type':'game'}]}
    monkeypatch.setattr(local_ai,'suggestions',compare)
    result=client.post('/api/gsm/game-matches/suggestions',json={'name':'STEINS GATE'})
    assert result.status_code==200 and result.json()['suggestions'][0]['series_key']=='old-game'
    with sqlite3.connect(path) as con:assert con.execute('SELECT count(*) FROM hub_aliases').fetchone()[0]==0


def test_exact_game_suggestion_rechecked_before_acceptance(matches):
    client,_,_,path=matches
    r=client.post('/api/gsm/game-matches/accept-suggestion',json={'name':'STEINS GATE','game_id':'old-game'})
    assert r.status_code==200
    with sqlite3.connect(path) as con:
        con.execute("INSERT INTO games VALUES('ambiguous','STEINS;GATE','Other scene','Visual Novel')")
    assert client.post('/api/gsm/game-matches/accept-suggestion',json={'name':'STEINS GATE','game_id':'old-game'}).status_code==409


def test_rounded_similarity_is_not_an_exact_match():
    from app.api.gsm_games import _suggest
    source='A long title with many repeated words and a final edition A'
    games=[{'id':'one','title':source[:-1]+'B','names':[source[:-1]+'B']}]
    rows=_suggest(source,games)
    assert rows and rows[0]['exact'] is False
