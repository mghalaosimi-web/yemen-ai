import os, sqlite3, json
from app.core.config import DB_PATH
from app.data.turso_adapter import TursoConnection

_DEFAULT_DB_PATH = DB_PATH


def is_turso_active() -> bool:
    return bool(
        DB_PATH == _DEFAULT_DB_PATH
        and os.getenv("YEMEN_AI_ENV", "").strip().lower() != "test"
        and os.getenv("TURSO_DATABASE_URL", "").strip()
        and os.getenv("TURSO_AUTH_TOKEN", "").strip()
    )


def connect():
    if is_turso_active():
        return TursoConnection(
            os.getenv("TURSO_DATABASE_URL", "").strip(),
            os.getenv("TURSO_AUTH_TOKEN", "").strip(),
        )
    c=sqlite3.connect(DB_PATH); c.row_factory=sqlite3.Row; return c

def initialize_database():
    with connect() as c:
      c.executescript('''
      CREATE TABLE IF NOT EXISTS datasets(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,description TEXT DEFAULT '',filename TEXT DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS activities(id INTEGER PRIMARY KEY AUTOINCREMENT,portal TEXT NOT NULL,action TEXT NOT NULL,details TEXT DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS cyber_academy_attempts(id INTEGER PRIMARY KEY AUTOINCREMENT,attempt_id TEXT NOT NULL UNIQUE,actor_id TEXT NOT NULL,path_id TEXT NOT NULL,module_id TEXT NOT NULL,score_percent INTEGER NOT NULL,passed INTEGER NOT NULL,answers_json TEXT NOT NULL,feedback_json TEXT NOT NULL,created_at TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS idx_cyber_academy_attempts_actor_created ON cyber_academy_attempts(actor_id, created_at DESC);
      CREATE TABLE IF NOT EXISTS cyber_execution_reports(id INTEGER PRIMARY KEY AUTOINCREMENT,job_id TEXT NOT NULL UNIQUE,actor_id TEXT NOT NULL,scenario_id TEXT NOT NULL,target_id TEXT,status TEXT NOT NULL,execution_ok INTEGER NOT NULL,evidence_sha256 TEXT NOT NULL,report_json TEXT NOT NULL,created_at TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS idx_cyber_execution_reports_actor_created ON cyber_execution_reports(actor_id, created_at DESC);
      CREATE INDEX IF NOT EXISTS idx_cyber_execution_reports_actor_scenario ON cyber_execution_reports(actor_id, scenario_id, execution_ok);
      CREATE TABLE IF NOT EXISTS cyber_incidents(id INTEGER PRIMARY KEY AUTOINCREMENT,incident_id TEXT NOT NULL UNIQUE,actor_id TEXT NOT NULL,title TEXT NOT NULL,severity TEXT NOT NULL DEFAULT 'medium',status TEXT NOT NULL DEFAULT 'open_for_review',source_ip TEXT DEFAULT '',mitre_json TEXT NOT NULL DEFAULT '[]',evidence_json TEXT NOT NULL DEFAULT '{}',analyst_notes TEXT DEFAULT '',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS idx_cyber_incidents_actor_created ON cyber_incidents(actor_id, created_at DESC);
      CREATE TABLE IF NOT EXISTS cyber_skills(skill_id TEXT PRIMARY KEY,name TEXT NOT NULL,name_ar TEXT NOT NULL,domain TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'DISCOVERED',tool_name TEXT DEFAULT '',success_count INTEGER NOT NULL DEFAULT 0,failure_count INTEGER NOT NULL DEFAULT 0,confidence REAL NOT NULL DEFAULT 0.0,last_tested_at TEXT DEFAULT '',evidence_ref TEXT DEFAULT '',limitations TEXT DEFAULT '');
      CREATE TABLE IF NOT EXISTS cyber_memory(id INTEGER PRIMARY KEY AUTOINCREMENT,memory_id TEXT NOT NULL UNIQUE,actor_id TEXT NOT NULL,layer TEXT NOT NULL,skill_id TEXT DEFAULT '',title TEXT NOT NULL,content TEXT NOT NULL,source TEXT DEFAULT '',verification_status TEXT NOT NULL DEFAULT 'observed',created_at TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS idx_cyber_memory_actor_layer ON cyber_memory(actor_id, layer, created_at DESC);
      CREATE TABLE IF NOT EXISTS cyber_missions(mission_id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,title TEXT NOT NULL,objective TEXT NOT NULL,mode TEXT NOT NULL DEFAULT 'autonomous_mission',status TEXT NOT NULL DEFAULT 'REQUESTED',plan_json TEXT NOT NULL DEFAULT '[]',report_json TEXT NOT NULL DEFAULT '{}',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS idx_cyber_missions_actor_created ON cyber_missions(actor_id, created_at DESC);
      CREATE TABLE IF NOT EXISTS knowledge(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,content TEXT NOT NULL,source TEXT DEFAULT 'manual',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY AUTOINCREMENT,session_id TEXT NOT NULL,role TEXT NOT NULL,content TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL,updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS api_keys(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,key_hash TEXT NOT NULL,active INTEGER DEFAULT 1,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,username TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL DEFAULT 'user',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS google_accounts(google_sub TEXT PRIMARY KEY,user_id INTEGER NOT NULL,email TEXT NOT NULL,name TEXT DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS deleted_accounts(identifier TEXT PRIMARY KEY,deleted_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS revoked_tokens(jti TEXT PRIMARY KEY,exp INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS study_courses(id INTEGER PRIMARY KEY AUTOINCREMENT,subject TEXT NOT NULL,title TEXT NOT NULL,content TEXT NOT NULL,uploader TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS ingestion_jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,dataset_id INTEGER,filename TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'queued',chunks INTEGER DEFAULT 0,error TEXT DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP,completed_at TEXT DEFAULT '');
      CREATE TABLE IF NOT EXISTS system_events(id INTEGER PRIMARY KEY AUTOINCREMENT,level TEXT NOT NULL DEFAULT 'info',event TEXT NOT NULL,details TEXT DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS memories(id INTEGER PRIMARY KEY AUTOINCREMENT,session_id TEXT NOT NULL,memory_type TEXT NOT NULL DEFAULT 'context',content TEXT NOT NULL,importance REAL DEFAULT 0.5,metadata TEXT DEFAULT '{}',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS answer_feedback(id INTEGER PRIMARY KEY AUTOINCREMENT,session_id TEXT NOT NULL,message TEXT NOT NULL,answer TEXT NOT NULL,rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),notes TEXT DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS training_runs(id INTEGER PRIMARY KEY AUTOINCREMENT,dataset_id INTEGER NOT NULL,actor TEXT DEFAULT '',status TEXT NOT NULL DEFAULT 'queued',chunks INTEGER DEFAULT 0,error TEXT DEFAULT '',metrics TEXT DEFAULT '{}',created_at TEXT DEFAULT CURRENT_TIMESTAMP,completed_at TEXT DEFAULT '');
      CREATE TABLE IF NOT EXISTS graph_nodes(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE,node_type TEXT NOT NULL DEFAULT 'concept',metadata TEXT DEFAULT '{}',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS graph_edges(id INTEGER PRIMARY KEY AUTOINCREMENT,source_id INTEGER NOT NULL,target_id INTEGER NOT NULL,relation TEXT NOT NULL DEFAULT 'related_to',weight REAL DEFAULT 1.0,metadata TEXT DEFAULT '{}',created_at TEXT DEFAULT CURRENT_TIMESTAMP,UNIQUE(source_id,target_id,relation));
      CREATE TABLE IF NOT EXISTS graph_sources(id INTEGER PRIMARY KEY AUTOINCREMENT,node_id INTEGER NOT NULL,source_ref TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS execution_traces(
        trace_id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL,
        ai_mode TEXT NOT NULL DEFAULT 'fast',
        route_selected TEXT NOT NULL DEFAULT 'standard',
        provider TEXT DEFAULT '',
        model TEXT DEFAULT '',
        latency_ms REAL DEFAULT 0.0,
        claim_grounding_used INTEGER DEFAULT 0,
        response_critic_used INTEGER DEFAULT 0,
        fallback_used INTEGER DEFAULT 0,
        error_summary TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS provider_keys(
        id TEXT PRIMARY KEY,
        owner_scope TEXT NOT NULL DEFAULT 'user',
        user_id TEXT DEFAULT '',
        provider TEXT NOT NULL,
        encrypted_key TEXT NOT NULL,
        masked_key TEXT NOT NULL,
        priority INTEGER NOT NULL DEFAULT 10,
        is_active INTEGER NOT NULL DEFAULT 1,
        last_test_status TEXT DEFAULT 'untested',
        last_tested_at TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS provider_capabilities(
        provider TEXT NOT NULL,
        model TEXT NOT NULL,
        supports_tools INTEGER NOT NULL DEFAULT 0,
        supports_vision INTEGER NOT NULL DEFAULT 0,
        supports_audio INTEGER NOT NULL DEFAULT 0,
        supports_streaming INTEGER NOT NULL DEFAULT 1,
        max_context INTEGER NOT NULL DEFAULT 8192,
        cost_tier TEXT NOT NULL DEFAULT 'free',
        enabled INTEGER NOT NULL DEFAULT 1,
        PRIMARY KEY (provider, model)
      );
      CREATE TABLE IF NOT EXISTS task_checkpoints(
        checkpoint_id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL,
        user_id TEXT NOT NULL DEFAULT '',
        project_id TEXT NOT NULL DEFAULT '',
        step_index INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'running',
        state_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS approval_requests(
        approval_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL DEFAULT '',
        action_type TEXT NOT NULL,
        target TEXT NOT NULL DEFAULT '',
        payload_summary TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'pending',
        decided_by TEXT DEFAULT '',
        decided_at TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS skill_forge_skills(
        skill_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL DEFAULT '',
        name TEXT NOT NULL,
        description TEXT DEFAULT '',
        steps_json TEXT NOT NULL DEFAULT '[]',
        test_assertions_json TEXT NOT NULL DEFAULT '[]',
        version INTEGER NOT NULL DEFAULT 1,
        status TEXT NOT NULL DEFAULT 'draft',
        test_passed INTEGER NOT NULL DEFAULT 0,
        previous_version_json TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
      );

      -- v10.1 Personal Knowledge & Bilingual Knowledge Extensions
      CREATE TABLE IF NOT EXISTS personal_facts(id INTEGER PRIMARY KEY AUTOINCREMENT, fact_id TEXT UNIQUE NOT NULL, subject TEXT NOT NULL, predicate TEXT NOT NULL, object TEXT NOT NULL, domain TEXT NOT NULL, language TEXT DEFAULT 'en', confidence REAL DEFAULT 1.0, source_id TEXT DEFAULT '', source_type TEXT DEFAULT 'personal_context', source_section TEXT DEFAULT '', visibility TEXT DEFAULT 'private', status TEXT DEFAULT 'active', created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP, superseded_by TEXT DEFAULT '', version INTEGER DEFAULT 1);
      CREATE TABLE IF NOT EXISTS personal_fact_versions(id INTEGER PRIMARY KEY AUTOINCREMENT, version_id TEXT UNIQUE NOT NULL, fact_id TEXT NOT NULL, value TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP, superseded_at TEXT DEFAULT '', source_id TEXT DEFAULT '');
      CREATE TABLE IF NOT EXISTS knowledge_versions(id INTEGER PRIMARY KEY AUTOINCREMENT, version_id TEXT UNIQUE NOT NULL, knowledge_id TEXT NOT NULL, previous_version_id TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'active', value TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP, superseded_at TEXT DEFAULT '', source_id TEXT DEFAULT '');
      CREATE TABLE IF NOT EXISTS knowledge_sources(id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT UNIQUE NOT NULL, source_type TEXT NOT NULL, location TEXT DEFAULT '', status TEXT DEFAULT 'active', metadata TEXT DEFAULT '{}', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS knowledge_conflicts(id INTEGER PRIMARY KEY AUTOINCREMENT, conflict_id TEXT UNIQUE NOT NULL, item_a_id TEXT NOT NULL, item_b_id TEXT NOT NULL, domain TEXT DEFAULT '', description TEXT DEFAULT '', status TEXT DEFAULT 'unresolved', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS knowledge_packs(id INTEGER PRIMARY KEY AUTOINCREMENT, pack_id TEXT UNIQUE NOT NULL, name TEXT NOT NULL, version TEXT DEFAULT '1.0', domain TEXT NOT NULL, language TEXT DEFAULT 'en', source TEXT DEFAULT '', scope TEXT DEFAULT 'public', checksum TEXT DEFAULT '', status TEXT DEFAULT 'active', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS project_states(id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT UNIQUE NOT NULL, name TEXT NOT NULL, description TEXT DEFAULT '', current_version TEXT DEFAULT '10.1', status TEXT DEFAULT 'active', architecture TEXT DEFAULT '', metadata TEXT DEFAULT '{}', updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS project_versions(id INTEGER PRIMARY KEY AUTOINCREMENT, id_str TEXT UNIQUE NOT NULL, project_id TEXT NOT NULL, version TEXT NOT NULL, summary TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS project_issues(id INTEGER PRIMARY KEY AUTOINCREMENT, issue_id TEXT UNIQUE NOT NULL, project_id TEXT NOT NULL, title TEXT NOT NULL, status TEXT DEFAULT 'open', priority TEXT DEFAULT 'medium', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS project_tasks(id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT UNIQUE NOT NULL, project_id TEXT NOT NULL, title TEXT NOT NULL, status TEXT DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS user_interaction_profiles(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT UNIQUE NOT NULL, preferred_response_language TEXT DEFAULT 'ar', preferred_detail_level TEXT DEFAULT 'medium', technical_depth TEXT DEFAULT 'high', communication_style TEXT DEFAULT 'direct', preferred_answer_format TEXT DEFAULT 'structured', active_projects TEXT DEFAULT '[]', frequently_used_terms TEXT DEFAULT '[]', updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS bilingual_concepts(id INTEGER PRIMARY KEY AUTOINCREMENT, concept_id TEXT UNIQUE NOT NULL, canonical_id TEXT NOT NULL, labels_json TEXT DEFAULT '{}', aliases_json TEXT DEFAULT '[]', definitions_json TEXT DEFAULT '{}', related_json TEXT DEFAULT '[]', updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS bilingual_aliases(alias TEXT NOT NULL, concept_id TEXT NOT NULL, language TEXT DEFAULT 'en', PRIMARY KEY (alias, concept_id));
      CREATE TABLE IF NOT EXISTS training_reports(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT UNIQUE NOT NULL, documents_processed INTEGER DEFAULT 0, chunks_created INTEGER DEFAULT 0, concepts_created INTEGER DEFAULT 0, relationships_created INTEGER DEFAULT 0, bilingual_links_created INTEGER DEFAULT 0, duplicates_skipped INTEGER DEFAULT 0, conflicts_detected INTEGER DEFAULT 0, failures INTEGER DEFAULT 0, duration_seconds REAL DEFAULT 0.0, status TEXT DEFAULT 'completed', details_json TEXT DEFAULT '{}', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS batch_training_jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT UNIQUE NOT NULL, status TEXT DEFAULT 'pending', total_sources INTEGER DEFAULT 0, processed_sources INTEGER DEFAULT 0, successful_sources INTEGER DEFAULT 0, failed_sources INTEGER DEFAULT 0, current_source TEXT DEFAULT '', started_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP, completed_at TEXT DEFAULT '');

      CREATE TABLE IF NOT EXISTS notifications(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          owner_username TEXT DEFAULT '',
          target_role TEXT DEFAULT '',
          category TEXT NOT NULL DEFAULT 'system',
          level TEXT NOT NULL DEFAULT 'info',
          title TEXT NOT NULL,
          message TEXT DEFAULT '',
          metadata_json TEXT DEFAULT '{}',
          is_read INTEGER NOT NULL DEFAULT 0,
          read_at TEXT DEFAULT '',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS notification_preferences(
          username TEXT PRIMARY KEY,
          in_app_enabled INTEGER NOT NULL DEFAULT 1,
          sse_enabled INTEGER NOT NULL DEFAULT 1,
          email_enabled INTEGER NOT NULL DEFAULT 0,
          muted_categories_json TEXT NOT NULL DEFAULT '[]',
          min_level TEXT NOT NULL DEFAULT 'info',
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS cyber_modules(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          slug TEXT UNIQUE NOT NULL,
          title TEXT NOT NULL,
          category TEXT NOT NULL DEFAULT 'Foundations',
          description TEXT DEFAULT '',
          content TEXT DEFAULT '',
          status TEXT NOT NULL DEFAULT 'pending',
          progress INTEGER NOT NULL DEFAULT 0,
          sort_order INTEGER NOT NULL DEFAULT 0,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS cyber_labs(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          title TEXT NOT NULL,
          category TEXT NOT NULL DEFAULT 'Web',
          difficulty TEXT NOT NULL DEFAULT 'beginner',
          objective TEXT NOT NULL,
          target_hint TEXT DEFAULT '',
          status TEXT NOT NULL DEFAULT 'todo',
          writeup TEXT DEFAULT '',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS cyber_notes(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          owner_username TEXT NOT NULL DEFAULT '',
          title TEXT NOT NULL,
          tag TEXT NOT NULL DEFAULT 'General',
          content TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS cyber_knowledge(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          owner_username TEXT NOT NULL DEFAULT '',
          title TEXT NOT NULL,
          source_type TEXT NOT NULL DEFAULT 'note',
          filename TEXT DEFAULT '',
          content TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS cyber_subscriptions(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          username TEXT UNIQUE NOT NULL,
          plan TEXT NOT NULL DEFAULT 'pro',
          status TEXT NOT NULL DEFAULT 'active',
          granted_by TEXT DEFAULT '',
          expires_at TEXT DEFAULT '',
          notes TEXT DEFAULT '',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP
      );
      CREATE TABLE IF NOT EXISTS cyber_user_progress(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          username TEXT NOT NULL,
          item_type TEXT NOT NULL,
          item_id INTEGER NOT NULL,
          status TEXT NOT NULL DEFAULT 'pending',
          progress INTEGER NOT NULL DEFAULT 0,
          writeup TEXT DEFAULT '',
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(username, item_type, item_id)
      );

      CREATE INDEX IF NOT EXISTS idx_pf_domain ON personal_facts(domain);
      CREATE INDEX IF NOT EXISTS idx_pf_status ON personal_facts(status);
      CREATE INDEX IF NOT EXISTS idx_pf_visibility ON personal_facts(visibility);
      CREATE INDEX IF NOT EXISTS idx_kp_domain ON knowledge_packs(domain);
      CREATE INDEX IF NOT EXISTS idx_kp_scope ON knowledge_packs(scope);
      CREATE INDEX IF NOT EXISTS idx_ks_source ON knowledge_sources(source_id);
      CREATE INDEX IF NOT EXISTS idx_notif_owner ON notifications(owner_username, is_read, created_at);
      CREATE INDEX IF NOT EXISTS idx_notif_role ON notifications(target_role, is_read, created_at);
      ''')
      for _tbl in ('cyber_notes', 'cyber_knowledge'):
          _cols = {
              row['name'] if isinstance(row, (sqlite3.Row, dict)) else row[1]
              for row in c.execute(f'PRAGMA table_info({_tbl})').fetchall()
          }
          if 'owner_username' not in _cols:
              c.execute(f"ALTER TABLE {_tbl} ADD COLUMN owner_username TEXT NOT NULL DEFAULT ''")
      existing_api_key_cols = {
          row['name'] if isinstance(row, (sqlite3.Row, dict)) else row[1]
          for row in c.execute('PRAGMA table_info(api_keys)').fetchall()
      }
      api_key_migrations = {
          'key_prefix': "TEXT DEFAULT ''",
          'owner_username': "TEXT DEFAULT ''",
          'scopes_json': "TEXT DEFAULT '[\"read\"]'",
          'rate_limit_rpm': 'INTEGER DEFAULT 60',
          'expires_at': "TEXT DEFAULT ''",
          'revoked_at': "TEXT DEFAULT ''",
          'last_used_at': "TEXT DEFAULT ''",
      }
      for col_name, col_def in api_key_migrations.items():
          if col_name not in existing_api_key_cols:
              c.execute(f'ALTER TABLE api_keys ADD COLUMN {col_name} {col_def}')
      c.execute('CREATE INDEX IF NOT EXISTS idx_api_keys_owner ON api_keys(owner_username)')
      c.execute('CREATE INDEX IF NOT EXISTS idx_api_keys_prefix ON api_keys(key_prefix)')

def add_activity(portal,action,details=''):
    with connect() as c:c.execute('INSERT INTO activities(portal,action,details) VALUES (?,?,?)',(portal,action,details))
def create_dataset(name,description='',filename=''):
    with connect() as c:return c.execute('INSERT INTO datasets(name,description,filename) VALUES (?,?,?)',(name,description,filename)).lastrowid
def list_datasets():
    with connect() as c:return [dict(x) for x in c.execute('SELECT * FROM datasets ORDER BY id DESC').fetchall()]
def list_activities(limit=100):
    with connect() as c:return [dict(x) for x in c.execute('SELECT * FROM activities ORDER BY id DESC LIMIT ?',(limit,)).fetchall()]
def add_knowledge(title,content,source='manual'):
    with connect() as c:return c.execute('INSERT INTO knowledge(title,content,source) VALUES (?,?,?)',(title,content,source)).lastrowid
def search_knowledge(query,limit=5):
    q=f'%{query}%'
    with connect() as c:return [dict(x) for x in c.execute('SELECT * FROM knowledge WHERE title LIKE ? OR content LIKE ? ORDER BY id DESC LIMIT ?',(q,q,limit)).fetchall()]
def list_knowledge():
    with connect() as c:return [dict(x) for x in c.execute('SELECT * FROM knowledge ORDER BY id DESC').fetchall()]
def save_message(session_id,role,content):
    with connect() as c:c.execute('INSERT INTO conversations(session_id,role,content) VALUES (?,?,?)',(session_id,role,content))
def conversation_history(session_id,limit=20):
    with connect() as c:return [dict(x) for x in c.execute('SELECT * FROM conversations WHERE session_id=? ORDER BY id DESC LIMIT ?',(session_id,limit)).fetchall()][::-1]
def stats():
    queries = {
        'datasets': 'SELECT COUNT(*) n FROM datasets',
        'activities': 'SELECT COUNT(*) n FROM activities',
        'knowledge': 'SELECT COUNT(*) n FROM knowledge',
        'messages': 'SELECT COUNT(*) n FROM conversations',
    }
    with connect() as c:
        return {name: c.execute(query).fetchone()['n'] for name, query in queries.items()}


def get_user(username):
    # Usernames are case-insensitive for sign-in, matching registration semantics.
    # Fail closed if pre-existing legacy rows contain case-variant duplicates:
    # selecting an arbitrary row could authenticate the wrong account.
    normalized = str(username or '').strip()
    with connect() as c:
        rows=c.execute(
            'SELECT * FROM users WHERE username=? COLLATE NOCASE ORDER BY id LIMIT 2',
            (normalized,),
        ).fetchall()
        if len(rows) != 1:
            return None
        return dict(rows[0])
def create_user(username,password_hash,role='user'):
    with connect() as c:return c.execute('INSERT INTO users(username,password_hash,role) VALUES (?,?,?)',(username,password_hash,role)).lastrowid

def update_user_password_hash(username: str, password_hash: str, expected_hash: str) -> bool:
    """Upgrade a password hash only if the stored value has not changed concurrently."""
    with connect() as c:
        cur = c.execute(
            'UPDATE users SET password_hash=? WHERE username=? COLLATE NOCASE AND password_hash=?',
            (password_hash, username, expected_hash),
        )
        return cur.rowcount == 1
def list_users():
    with connect() as c:return [dict(x) for x in c.execute('SELECT id,username,role,created_at FROM users ORDER BY id').fetchall()]


def ensure_demo_users(password_hash, repair_existing=False, verify_fn=None):
    """Create missing demo users and optionally repair prototype credentials.

    repair_existing is intended only for local development so an older prototype
    database cannot leave the documented demo accounts permanently unusable.
    Production keeps existing credentials untouched.
    """
    demo=[('admin','admin'),('developer','developer'),('trainer','trainer'),('user','user')]
    with connect() as c:
        for username,role in demo:
            row=c.execute('SELECT id,password_hash,role FROM users WHERE username=?',(username,)).fetchone()
            if not row:
                c.execute('INSERT INTO users(username,password_hash,role) VALUES (?,?,?)',(username,password_hash,role))
            elif repair_existing and row['role']==role:
                needs_repair = (not verify_fn(row['password_hash'])) if verify_fn else (row['password_hash']!=password_hash)
                if needs_repair:
                    c.execute('UPDATE users SET password_hash=? WHERE id=?',(password_hash,row['id']))


def latest_dataset_by_filename(filename):
    with connect() as c:
        r=c.execute('SELECT * FROM datasets WHERE filename=? ORDER BY id DESC LIMIT 1',(filename,)).fetchone(); return dict(r) if r else None
def create_ingestion_job(dataset_id,filename):
    with connect() as c:return c.execute("INSERT INTO ingestion_jobs(dataset_id,filename,status) VALUES (?,?, 'processing')",(dataset_id,filename)).lastrowid
def complete_ingestion_job(job_id,chunks):
    with connect() as c:c.execute("UPDATE ingestion_jobs SET status='completed',chunks=?,completed_at=CURRENT_TIMESTAMP WHERE id=?",(chunks,job_id))
def fail_ingestion_job(job_id,error):
    with connect() as c:c.execute("UPDATE ingestion_jobs SET status='failed',error=?,completed_at=CURRENT_TIMESTAMP WHERE id=?",(str(error)[:1000],job_id))
def list_ingestion_jobs(limit=50):
    with connect() as c:return [dict(x) for x in c.execute('SELECT * FROM ingestion_jobs ORDER BY id DESC LIMIT ?',(limit,)).fetchall()]

def delete_dataset(dataset_id):
    with connect() as c:
        cur=c.execute('DELETE FROM datasets WHERE id=?',(dataset_id,)); return cur.rowcount

def delete_knowledge(knowledge_id):
    with connect() as c:
        cur=c.execute('DELETE FROM knowledge WHERE id=?',(knowledge_id,)); return cur.rowcount

def clear_conversation(session_id):
    with connect() as c:
        cur=c.execute('DELETE FROM conversations WHERE session_id=?',(session_id,)); return cur.rowcount


def clear_answer_feedback(session_id):
    with connect() as c:
        return c.execute('DELETE FROM answer_feedback WHERE session_id=?',(session_id,)).rowcount


def create_user_safe(username,password_hash,role='user'):
    """Create a user once, treating username casing as equivalent.

    BEGIN IMMEDIATE serializes competing registration attempts before the
    existence check, so parallel requests cannot create case-variant duplicates.
    """
    normalized = str(username or '').strip().lower()
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        existing = c.execute(
            'SELECT id FROM users WHERE username=? COLLATE NOCASE',
            (normalized,)
        ).fetchone()
        if existing:
            return None
        try:
            return c.execute(
                'INSERT INTO users(username,password_hash,role) VALUES (?,?,?)',
                (normalized,password_hash,role)
            ).lastrowid
        except sqlite3.IntegrityError:
            return None

def update_user_role(user_id,role):
    with connect() as c:
        cur=c.execute('UPDATE users SET role=? WHERE id=?',(role,user_id)); return cur.rowcount

def delete_user(user_id):
    with connect() as c:
        row = c.execute('SELECT username FROM users WHERE id=?', (user_id,)).fetchone()
        if not row:
            return 0
        g_rows = c.execute('SELECT google_sub FROM google_accounts WHERE user_id=?', (user_id,)).fetchall()
        c.execute('DELETE FROM google_accounts WHERE user_id=?', (user_id,))
        cur = c.execute('DELETE FROM users WHERE id=?', (user_id,))
        if cur.rowcount:
            c.execute(
                'INSERT OR REPLACE INTO deleted_accounts(identifier, deleted_at) VALUES (?, CURRENT_TIMESTAMP)',
                (f"user:{str(row['username']).strip().lower()}",),
            )
            for g in g_rows:
                sub = str(g['google_sub'] or '').strip()
                if sub:
                    c.execute(
                        'INSERT OR REPLACE INTO deleted_accounts(identifier, deleted_at) VALUES (?, CURRENT_TIMESTAMP)',
                        (f'google:{sub}',),
                    )
        return cur.rowcount

def is_account_deleted(username, google_sub=''):
    user_key = f'user:{str(username or "").strip().lower()}'
    sub = str(google_sub or '').strip()
    with connect() as c:
        if sub:
            r = c.execute(
                'SELECT 1 FROM deleted_accounts WHERE identifier IN (?, ?) LIMIT 1',
                (user_key, f'google:{sub}'),
            ).fetchone()
        else:
            r = c.execute(
                'SELECT 1 FROM deleted_accounts WHERE identifier=? LIMIT 1',
                (user_key,),
            ).fetchone()
        return bool(r)

def clear_deleted_account(username, google_sub=''):
    user_key = f'user:{str(username or "").strip().lower()}'
    sub = str(google_sub or '').strip()
    with connect() as c:
        c.execute('DELETE FROM deleted_accounts WHERE identifier=?', (user_key,))
        if sub:
            c.execute('DELETE FROM deleted_accounts WHERE identifier=?', (f'google:{sub}',))

def get_user_by_id(user_id):
    with connect() as c:
        r=c.execute('SELECT id,username,role,created_at FROM users WHERE id=?',(user_id,)).fetchone(); return dict(r) if r else None

def get_or_create_google_user(google_sub, email, name='', password_hash_fn=None):
    owner_email = (os.getenv('YEMEN_AI_ADMIN_EMAIL') or 'm.gh.alaosimi@gmail.com').strip().lower()
    target_role = 'admin' if str(email or '').strip().lower() == owner_email else 'user'
    with connect() as c:
        link = c.execute('SELECT user_id FROM google_accounts WHERE google_sub=?', (google_sub,)).fetchone()
        if link:
            u = c.execute('SELECT id,username,role,created_at FROM users WHERE id=?', (link['user_id'],)).fetchone()
            if u:
                if target_role == 'admin' and u['role'] != 'admin':
                    c.execute("UPDATE users SET role='admin' WHERE id=?", (u['id'],))
                    u = c.execute('SELECT id,username,role,created_at FROM users WHERE id=?', (u['id'],)).fetchone()
                return dict(u)
        existing = c.execute('SELECT id,username,role,created_at FROM users WHERE username=?', (email,)).fetchone()
        if existing:
            user_id = existing['id']
            if target_role == 'admin' and existing['role'] != 'admin':
                c.execute("UPDATE users SET role='admin' WHERE id=?", (user_id,))
        else:
            pw_hash = password_hash_fn() if callable(password_hash_fn) else ''
            cur = c.execute('INSERT INTO users(username,password_hash,role) VALUES (?,?,?)', (email, pw_hash, target_role))
            user_id = cur.lastrowid
        c.execute(
            'INSERT INTO google_accounts(google_sub,user_id,email,name) VALUES (?,?,?,?) '
            'ON CONFLICT(google_sub) DO UPDATE SET user_id=excluded.user_id, email=excluded.email, name=excluded.name',
            (google_sub, user_id, email, name or ''),
        )
        u = c.execute('SELECT id,username,role,created_at FROM users WHERE id=?', (user_id,)).fetchone()
        return dict(u)

def set_setting(key,value):
    with connect() as c:
        c.execute("INSERT INTO settings(key,value,updated_at) VALUES (?,?,CURRENT_TIMESTAMP) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=CURRENT_TIMESTAMP",(key,json.dumps(value,ensure_ascii=False)))

def get_setting(key,default=None):
    with connect() as c:
        r=c.execute('SELECT value FROM settings WHERE key=?',(key,)).fetchone()
    if not r:return default
    try:return json.loads(r['value'])
    except Exception:return r['value']

def list_settings():
    with connect() as c:
        rows=c.execute('SELECT key,value,updated_at FROM settings ORDER BY key').fetchall()
    out=[]
    for r in rows:
        d=dict(r)
        try:d['value']=json.loads(d['value'])
        except Exception:pass
        out.append(d)
    return out

def add_system_event(level,event,details=''):
    with connect() as c:c.execute('INSERT INTO system_events(level,event,details) VALUES (?,?,?)',(level,event,details))

def list_system_events(limit=100):
    with connect() as c:return [dict(x) for x in c.execute('SELECT * FROM system_events ORDER BY id DESC LIMIT ?',(limit,)).fetchall()]

def record_execution_trace(
    trace_id: str,
    session_id: str,
    ai_mode: str = 'fast',
    route_selected: str = 'standard',
    provider: str = '',
    model: str = '',
    latency_ms: float = 0.0,
    claim_grounding_used: bool = False,
    response_critic_used: bool = False,
    fallback_used: bool = False,
    error_summary: str = '',
):
    with connect() as c:
        c.execute(
            '''
            INSERT OR REPLACE INTO execution_traces(
                trace_id, session_id, ai_mode, route_selected, provider, model,
                latency_ms, claim_grounding_used, response_critic_used, fallback_used, error_summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''',
            (
                str(trace_id)[:80],
                str(session_id)[:160],
                str(ai_mode)[:40],
                str(route_selected)[:80],
                str(provider)[:80],
                str(model)[:120],
                round(float(latency_ms or 0.0), 2),
                1 if claim_grounding_used else 0,
                1 if response_critic_used else 0,
                1 if fallback_used else 0,
                str(error_summary or '')[:300],
            ),
        )

def list_execution_traces(limit: int = 100):
    with connect() as c:
        return [
            dict(x)
            for x in c.execute(
                'SELECT * FROM execution_traces ORDER BY created_at DESC, rowid DESC LIMIT ?',
                (max(1, min(int(limit), 500)),),
            ).fetchall()
        ]


def get_dataset(dataset_id):
 with connect() as c:
  r=c.execute('SELECT * FROM datasets WHERE id=?',(dataset_id,)).fetchone(); return dict(r) if r else None
def create_training_run(dataset_id,actor,status='queued'):
 with connect() as c:return c.execute('INSERT INTO training_runs(dataset_id,actor,status) VALUES (?,?,?)',(dataset_id,actor,status)).lastrowid
def update_training_run(run_id,status,chunks=0,error='',metrics=None):
 with connect() as c:c.execute("UPDATE training_runs SET status=?,chunks=?,error=?,metrics=?,completed_at=CURRENT_TIMESTAMP WHERE id=?",(status,chunks,str(error)[:1000],json.dumps(metrics or {},ensure_ascii=False),run_id))
def list_training_runs(limit=50):
 with connect() as c: rows=[dict(x) for x in c.execute('SELECT * FROM training_runs ORDER BY id DESC LIMIT ?',(limit,)).fetchall()]
 for r in rows:
  try:r['metrics']=json.loads(r.get('metrics') or '{}')
  except Exception:r['metrics']={}
 return rows
def training_stats():
 with connect() as c:
  total=c.execute('SELECT COUNT(*) n FROM training_runs').fetchone()['n']; done=c.execute("SELECT COUNT(*) n FROM training_runs WHERE status='completed'").fetchone()['n']; failed=c.execute("SELECT COUNT(*) n FROM training_runs WHERE status='failed'").fetchone()['n']; chunks=c.execute("SELECT COALESCE(SUM(chunks),0) n FROM training_runs WHERE status='completed'").fetchone()['n']
 return {'total_runs':total,'completed':done,'failed':failed,'chunks_processed':chunks}

# v7.5 memory + answer quality layer
def save_memory(session_id, memory_type, content, importance=0.5, metadata=None):
    metadata = json.dumps(metadata or {}, ensure_ascii=False)
    with connect() as c:
        return c.execute('INSERT INTO memories(session_id,memory_type,content,importance,metadata) VALUES (?,?,?,?,?)',
                         (session_id,memory_type,content,float(importance),metadata)).lastrowid

def recent_memories(session_id, limit=8):
    with connect() as c:
        rows=c.execute('SELECT * FROM memories WHERE session_id=? ORDER BY importance DESC,id DESC LIMIT ?', (session_id,limit)).fetchall()
    out=[]
    for r in rows:
        d=dict(r)
        try:d['metadata']=json.loads(d.get('metadata') or '{}')
        except Exception:d['metadata']={}
        out.append(d)
    return out

def clear_memories(session_id):
    with connect() as c:
        return c.execute('DELETE FROM memories WHERE session_id=?',(session_id,)).rowcount

def add_answer_feedback(session_id, message, answer, rating, notes=''):
    with connect() as c:
        return c.execute('INSERT INTO answer_feedback(session_id,message,answer,rating,notes) VALUES (?,?,?,?,?)',
                         (session_id,message,answer,int(rating),notes)).lastrowid

def memory_stats(session_id=None):
    with connect() as c:
        if session_id:
            m=c.execute('SELECT COUNT(*) n FROM memories WHERE session_id=?',(session_id,)).fetchone()['n']
            f=c.execute('SELECT COUNT(*) n FROM answer_feedback WHERE session_id=?',(session_id,)).fetchone()['n']
        else:
            m=c.execute('SELECT COUNT(*) n FROM memories').fetchone()['n']
            f=c.execute('SELECT COUNT(*) n FROM answer_feedback').fetchone()['n']
    return {'memories':m,'feedback':f}


# v8.0 knowledge graph
def upsert_graph_node(name,node_type='concept',metadata=None):
    initialize_database()
    name=' '.join(str(name).strip().split())[:200]
    if not name: return None
    payload=json.dumps(metadata or {},ensure_ascii=False)
    with connect() as c:
        c.execute("INSERT INTO graph_nodes(name,node_type,metadata) VALUES (?,?,?) ON CONFLICT(name) DO UPDATE SET node_type=excluded.node_type,metadata=excluded.metadata",(name,node_type,payload))
        return c.execute('SELECT id FROM graph_nodes WHERE name=?',(name,)).fetchone()['id']

def upsert_graph_edge(source_id,target_id,relation='related_to',weight=1.0,metadata=None):
    initialize_database()
    if not source_id or not target_id or source_id==target_id:return None
    if source_id>target_id: source_id,target_id=target_id,source_id
    payload=json.dumps(metadata or {},ensure_ascii=False)
    with connect() as c:
        c.execute("INSERT INTO graph_edges(source_id,target_id,relation,weight,metadata) VALUES (?,?,?,?,?) ON CONFLICT(source_id,target_id,relation) DO UPDATE SET weight=MAX(graph_edges.weight,excluded.weight),metadata=excluded.metadata",(source_id,target_id,relation,float(weight),payload))
        return c.execute('SELECT id FROM graph_edges WHERE source_id=? AND target_id=? AND relation=?',(source_id,target_id,relation)).fetchone()['id']

def graph_overview(limit=300):
    initialize_database()
    with connect() as c:
        nodes=[dict(x) for x in c.execute('SELECT id,name,node_type,metadata,created_at FROM graph_nodes ORDER BY id DESC LIMIT ?',(limit,)).fetchall()]
        edges=[dict(x) for x in c.execute('SELECT * FROM graph_edges ORDER BY weight DESC,id DESC LIMIT ?',(limit*2,)).fetchall()]
    return {'nodes':nodes,'edges':edges,'stats':{'nodes':len(nodes),'edges':len(edges)}}

def graph_search(query,limit=20):
    initialize_database()
    q=f'%{query.strip()}%'
    with connect() as c:
        return [dict(x) for x in c.execute('SELECT * FROM graph_nodes WHERE name LIKE ? ORDER BY name LIMIT ?',(q,limit)).fetchall()]

def clear_graph():
    initialize_database()
    with connect() as c:
        e=c.execute('DELETE FROM graph_edges').rowcount; n=c.execute('DELETE FROM graph_nodes').rowcount
    return {'nodes':n,'edges':e}


def revoke_jti(jti: str, exp: int, now_ts: int) -> None:
    with connect() as c:
        c.execute('DELETE FROM revoked_tokens WHERE exp < ?', (now_ts,))
        c.execute('INSERT OR REPLACE INTO revoked_tokens(jti, exp) VALUES (?, ?)', (jti, exp))


def is_jti_revoked(jti: str) -> bool:
    with connect() as c:
        row = c.execute('SELECT 1 FROM revoked_tokens WHERE jti = ?', (jti,)).fetchone()
        return row is not None


def ensure_bootstrap_admin(username: str, password_hash: str) -> bool:
    """Create the initial production admin only if no admin account exists yet."""
    with connect() as c:
        existing_admin = c.execute("SELECT id FROM users WHERE role = 'admin' LIMIT 1").fetchone()
        if existing_admin:
            return False
        existing_user = c.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
        if existing_user:
            return False
        c.execute('INSERT INTO users(username, password_hash, role) VALUES (?, ?, ?)', (username, password_hash, 'admin'))
        return True


def add_study_course(subject: str, title: str, content: str, uploader: str) -> int:
    with connect() as c:
        return c.execute(
            'INSERT INTO study_courses(subject, title, content, uploader) VALUES (?, ?, ?, ?)',
            (subject, title, content, uploader),
        ).lastrowid


def list_study_courses(subject: str | None = None):
    with connect() as c:
        if subject:
            rows = c.execute(
                'SELECT id, subject, title, content, uploader, created_at FROM study_courses WHERE subject = ? ORDER BY id DESC',
                (subject,),
            ).fetchall()
        else:
            rows = c.execute(
                'SELECT id, subject, title, content, uploader, created_at FROM study_courses ORDER BY id DESC'
            ).fetchall()
        return [dict(r) for r in rows]


def cleanup_old_notifications(days: int = 30) -> int:
    """Delete notifications older than `days` days and return the number removed."""
    days_val = max(1, int(days))
    with connect() as c:
        cur = c.execute(
            "DELETE FROM notifications WHERE created_at < datetime('now', ?)",
            (f'-{days_val} days',),
        )
        return cur.rowcount


# ---------------------------------------------------------------------------
# Private Cybersecurity Specialization (Owner-Only)
# ---------------------------------------------------------------------------

_DEFAULT_CYBER_MODULES = [
    (
        'network-security',
        'أساسيات أمن الشبكات وتحليل الحزم (Network Security & Wireshark)',
        'Networking',
        'فهم طبقات TCP/IP، الجدران النارية، تحليل الترافيك عبر Wireshark، واكتشاف المسح والتطفل.',
        'المحاور: OSI & TCP/IP، DNS/HTTP/TLS، فحص المنافذ بـ Nmap، قراءة ملفات PCAP، قواعد Firewall وIDS/IPS.',
        'in_progress',
        35,
        1,
    ),
    (
        'linux-hardening',
        'أمن أنظمة Linux وإدارة الصلاحيات (Linux & Hardening)',
        'Systems',
        'إتقان سطر أوامر Linux، صلاحيات الملفات، العمليات، خدمات النظام، وتحصين الخوادم.',
        'المحاور: chmod/chown/SUID، تحليل السجلات (/var/log)، تأمين SSH، إدارة systemd، وفحص العمليات المشبوهة.',
        'pending',
        0,
        2,
    ),
    (
        'web-owasp',
        'أمن تطبيقات الويب واختبار الاختراق (OWASP Top 10)',
        'Web Security',
        'تحليل واكتشاف ثغرات الويب الشائعة وكيفية معالجتها برمجياً بأمان.',
        'المحاور: SQL Injection، XSS، CSRF، SSRF، IDOR، كسر المصادقة وJWT، ورفع الملفات الآمن.',
        'pending',
        0,
        3,
    ),
    (
        'python-sec-automation',
        'بايثون للأمن السيبراني والأتمتة (Security Automation)',
        'Scripting',
        'كتابة أدوات فحص الشبكات، تحليل السجلات، وأتمتة مهام التدقيق الأمني بلغة Python.',
        'المحاور: sockets، requests، تحليل JSON/Logs، أتمتة فحص الشهادات والروابط، ومراجعة الكود.',
        'pending',
        0,
        4,
    ),
    (
        'soc-incident-response',
        'عمليات الأمن السيبراني والاستجابة للحوادث (SOC & IR)',
        'Defense',
        'مراقبة التنبيهات، تتبع التهديدات، تحليل المؤشرات (IOCs)، وخطة الاستجابة للحوادث.',
        'المحاور: SIEM، تحليل هجمات Brute Force وPhishing، الاحتواء والتعافي، وتوثيق تقارير الحوادث.',
        'pending',
        0,
        5,
    ),
    (
        'crypto-secure-arch',
        'التشفير والهندسة البرمجية الآمنة (Cryptography & Secure Design)',
        'Cryptography',
        'التشفير المتماثل وغير المتماثل، التجزئة (Hashing)، التوقيع الرقمي، وتصميم الأنظمة الآمنة.',
        'المحاور: AES/RSA/ECC، SHA-256 وArgon2/bcrypt، إدارة المفاتيح، TLS 1.3، ونمذجة التهديدات (Threat Modeling).',
        'pending',
        0,
        6,
    ),
]

_DEFAULT_CYBER_LABS = [
    (
        'مختبر فحص المنافذ والخدمات بـ Nmap',
        'Network',
        'beginner',
        'تحديد المنافذ المفتوحة وإصدارات الخدمات في بيئة معملية محلية وتحليل سطح الهجوم.',
        'استخدم nmap -sV -sC على بيئة مختبر محلية مثل Metasploitable أو حاوية Docker معزولة.',
        'in_progress',
        '',
    ),
    (
        'تحدي حقن SQL واكتشاف الاستعلامات الضعيفة',
        'Web',
        'beginner',
        'فهم كيف يحدث SQL Injection في استعلامات غير محمية وإصلاحه باستخدام Parameterized Queries.',
        'قارن بين دمج النصوص في SQL وبين تمرير المعاملات (?, ?).',
        'todo',
        '',
    ),
    (
        'تحليل حزم HTTP وTLS في Wireshark',
        'Network',
        'intermediate',
        'استخراج طلبات HTTP وتحديد الجلسات المشبوهة من ملف PCAP تجريبي.',
        'جرّب فلاتر العرض: http.request أو tls.handshake.',
        'todo',
        '',
    ),
    (
        'مختبر صلاحيات Linux وملفات SUID',
        'Linux',
        'intermediate',
        'البحث عن ملفات SUID غير الاعتيادية ومراجعة صلاحيات sudoers لتأمين النظام.',
        'الأمر الشائع للفحص: find / -perm -4000 2>/dev/null',
        'todo',
        '',
    ),
    (
        'مراجعة أمان JWT وملفات تعريف الارتباط',
        'Web',
        'intermediate',
        'التحقق من خوارزمية التوقيع، مدة الصلاحية، وإعدادات HttpOnly وSameSite.',
        'تحقق دائماً من رفض خوارزمية none والتحقق من exp وaud.',
        'todo',
        '',
    ),
    (
        'تحليل سجلات الهجوم واكتشاف Brute Force',
        'SOC',
        'advanced',
        'قراءة سجل auth.log أو access.log واستخراج عناوين IP المهاجمة واقتراح قاعدة حظر.',
        'ابحث عن تكرار 401/403 أو Failed password لنفس الـ IP خلال نافذة زمنية قصيرة.',
        'todo',
        '',
    ),
]


def ensure_cyber_seed_data() -> None:
    with connect() as c:
        mod_count = c.execute('SELECT COUNT(*) FROM cyber_modules').fetchone()[0]
        if mod_count == 0:
            c.executemany(
                'INSERT INTO cyber_modules(slug, title, category, description, content, status, progress, sort_order) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                _DEFAULT_CYBER_MODULES,
            )
        lab_count = c.execute('SELECT COUNT(*) FROM cyber_labs').fetchone()[0]
        if lab_count == 0:
            c.executemany(
                'INSERT INTO cyber_labs(title, category, difficulty, objective, target_hint, status, writeup) VALUES (?, ?, ?, ?, ?, ?, ?)',
                _DEFAULT_CYBER_LABS,
            )


def list_cyber_modules() -> list[dict]:
    ensure_cyber_seed_data()
    with connect() as c:
        rows = c.execute(
            'SELECT id, slug, title, category, description, content, status, progress, sort_order, updated_at FROM cyber_modules ORDER BY sort_order ASC, id ASC'
        ).fetchall()
        return [dict(r) for r in rows]


def add_cyber_module(slug: str, title: str, category: str, description: str, content: str, status: str = 'pending', progress: int = 0) -> int:
    ensure_cyber_seed_data()
    with connect() as c:
        max_order = c.execute('SELECT COALESCE(MAX(sort_order), 0) FROM cyber_modules').fetchone()[0]
        return c.execute(
            'INSERT INTO cyber_modules(slug, title, category, description, content, status, progress, sort_order) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (slug, title, category, description, content, status, max(0, min(100, int(progress))), int(max_order) + 1),
        ).lastrowid


def update_cyber_module(module_id: int, status: str | None = None, progress: int | None = None, content: str | None = None) -> bool:
    with connect() as c:
        row = c.execute('SELECT id, status, progress, content FROM cyber_modules WHERE id = ?', (module_id,)).fetchone()
        if not row:
            return False
        new_status = status if status is not None else row['status']
        new_progress = max(0, min(100, int(progress))) if progress is not None else row['progress']
        if status == 'completed' and progress is None:
            new_progress = 100
        elif status == 'pending' and progress is None:
            new_progress = 0
        new_content = content if content is not None else row['content']
        c.execute(
            'UPDATE cyber_modules SET status = ?, progress = ?, content = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
            (new_status, new_progress, new_content, module_id),
        )
        return True


def list_cyber_labs() -> list[dict]:
    ensure_cyber_seed_data()
    with connect() as c:
        rows = c.execute(
            'SELECT id, title, category, difficulty, objective, target_hint, status, writeup, created_at, updated_at FROM cyber_labs ORDER BY id ASC'
        ).fetchall()
        return [dict(r) for r in rows]


def add_cyber_lab(title: str, category: str, difficulty: str, objective: str, target_hint: str = '') -> int:
    ensure_cyber_seed_data()
    with connect() as c:
        return c.execute(
            'INSERT INTO cyber_labs(title, category, difficulty, objective, target_hint) VALUES (?, ?, ?, ?, ?)',
            (title, category, difficulty, objective, target_hint),
        ).lastrowid


def update_cyber_lab(lab_id: int, status: str | None = None, writeup: str | None = None) -> bool:
    with connect() as c:
        row = c.execute('SELECT id, status, writeup FROM cyber_labs WHERE id = ?', (lab_id,)).fetchone()
        if not row:
            return False
        new_status = status if status is not None else row['status']
        new_writeup = writeup if writeup is not None else row['writeup']
        c.execute(
            'UPDATE cyber_labs SET status = ?, writeup = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
            (new_status, new_writeup, lab_id),
        )
        return True


def list_cyber_notes(owner_username: str = '') -> list[dict]:
    with connect() as c:
        if owner_username:
            rows = c.execute(
                "SELECT id, owner_username, title, tag, content, created_at, updated_at FROM cyber_notes WHERE owner_username = ? OR owner_username = '' ORDER BY id DESC",
                (owner_username,),
            ).fetchall()
        else:
            rows = c.execute(
                'SELECT id, owner_username, title, tag, content, created_at, updated_at FROM cyber_notes ORDER BY id DESC'
            ).fetchall()
        return [dict(r) for r in rows]


def add_cyber_note(title: str, tag: str, content: str, owner_username: str = '') -> int:
    with connect() as c:
        return c.execute(
            'INSERT INTO cyber_notes(owner_username, title, tag, content) VALUES (?, ?, ?, ?)',
            (owner_username, title, tag, content),
        ).lastrowid


def delete_cyber_note(note_id: int, owner_username: str = '') -> bool:
    with connect() as c:
        if owner_username:
            cur = c.execute(
                "DELETE FROM cyber_notes WHERE id = ? AND (owner_username = ? OR owner_username = '')",
                (note_id, owner_username),
            )
        else:
            cur = c.execute('DELETE FROM cyber_notes WHERE id = ?', (note_id,))
        return cur.rowcount > 0


def list_cyber_knowledge(owner_username: str = '') -> list[dict]:
    with connect() as c:
        if owner_username:
            rows = c.execute(
                "SELECT id, owner_username, title, source_type, filename, content, created_at FROM cyber_knowledge WHERE owner_username = ? OR owner_username = '' ORDER BY id DESC",
                (owner_username,),
            ).fetchall()
        else:
            rows = c.execute(
                'SELECT id, owner_username, title, source_type, filename, content, created_at FROM cyber_knowledge ORDER BY id DESC'
            ).fetchall()
        return [dict(r) for r in rows]


def add_cyber_knowledge(title: str, content: str, source_type: str = 'note', filename: str = '', owner_username: str = '') -> int:
    with connect() as c:
        return c.execute(
            'INSERT INTO cyber_knowledge(owner_username, title, source_type, filename, content) VALUES (?, ?, ?, ?, ?)',
            (owner_username, title, source_type, filename, content),
        ).lastrowid


def delete_cyber_knowledge(item_id: int, owner_username: str = '') -> bool:
    with connect() as c:
        if owner_username:
            cur = c.execute(
                "DELETE FROM cyber_knowledge WHERE id = ? AND (owner_username = ? OR owner_username = '')",
                (item_id, owner_username),
            )
        else:
            cur = c.execute('DELETE FROM cyber_knowledge WHERE id = ?', (item_id,))
        return cur.rowcount > 0


def get_cyber_subscription(username: str) -> dict | None:
    uname = (username or '').strip().lower()
    if not uname:
        return None
    with connect() as c:
        row = c.execute(
            'SELECT id, username, plan, status, granted_by, expires_at, notes, created_at, updated_at FROM cyber_subscriptions WHERE lower(username) = ?',
            (uname,),
        ).fetchone()
        if not row:
            return None
        sub = dict(row)
        if sub.get('status') != 'active':
            return None
        exp = (sub.get('expires_at') or '').strip()
        if exp:
            from datetime import datetime, timezone
            try:
                exp_dt = datetime.fromisoformat(exp.replace('Z', '+00:00'))
                if exp_dt.tzinfo is None:
                    exp_dt = exp_dt.replace(tzinfo=timezone.utc)
                if exp_dt < datetime.now(timezone.utc):
                    return None
            except ValueError:
                pass
        return sub


def list_cyber_subscriptions() -> list[dict]:
    with connect() as c:
        rows = c.execute(
            'SELECT id, username, plan, status, granted_by, expires_at, notes, created_at, updated_at FROM cyber_subscriptions ORDER BY id DESC'
        ).fetchall()
        return [dict(r) for r in rows]


def grant_cyber_subscription(username: str, plan: str = 'pro', granted_by: str = 'owner', expires_at: str = '', notes: str = '') -> dict:
    uname = (username or '').strip()
    with connect() as c:
        c.execute(
            '''
            INSERT INTO cyber_subscriptions(username, plan, status, granted_by, expires_at, notes)
            VALUES (?, ?, 'active', ?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET
                plan = excluded.plan,
                status = 'active',
                granted_by = excluded.granted_by,
                expires_at = excluded.expires_at,
                notes = excluded.notes,
                updated_at = CURRENT_TIMESTAMP
            ''',
            (uname, plan, granted_by, expires_at, notes),
        )
        row = c.execute(
            'SELECT id, username, plan, status, granted_by, expires_at, notes, created_at, updated_at FROM cyber_subscriptions WHERE username = ?',
            (uname,),
        ).fetchone()
        return dict(row)


def revoke_cyber_subscription(username: str) -> bool:
    uname = (username or '').strip().lower()
    with connect() as c:
        cur = c.execute(
            "UPDATE cyber_subscriptions SET status = 'suspended', updated_at = CURRENT_TIMESTAMP WHERE lower(username) = ?",
            (uname,),
        )
        return cur.rowcount > 0


def list_cyber_modules_for_user(username: str) -> list[dict]:
    modules = list_cyber_modules()
    with connect() as c:
        rows = c.execute(
            "SELECT item_id, status, progress FROM cyber_user_progress WHERE lower(username) = ? AND item_type = 'module'",
            (username.lower(),),
        ).fetchall()
    by_id = {r['item_id']: dict(r) for r in rows}
    for m in modules:
        ov = by_id.get(m['id'])
        if ov:
            m['status'] = ov['status']
            m['progress'] = ov['progress']
    return modules


def set_cyber_user_module_progress(username: str, module_id: int, status: str | None = None, progress: int | None = None) -> bool:
    with connect() as c:
        exists = c.execute('SELECT id FROM cyber_modules WHERE id = ?', (module_id,)).fetchone()
        if not exists:
            return False
        cur_row = c.execute(
            "SELECT status, progress FROM cyber_user_progress WHERE lower(username) = ? AND item_type = 'module' AND item_id = ?",
            (username.lower(), module_id),
        ).fetchone()
        cur_status = cur_row['status'] if cur_row else 'pending'
        cur_prog = cur_row['progress'] if cur_row else 0
        new_status = status if status is not None else cur_status
        new_prog = max(0, min(100, int(progress))) if progress is not None else cur_prog
        if status == 'completed' and progress is None:
            new_prog = 100
        elif status == 'pending' and progress is None:
            new_prog = 0
        c.execute(
            '''
            INSERT INTO cyber_user_progress(username, item_type, item_id, status, progress)
            VALUES (?, 'module', ?, ?, ?)
            ON CONFLICT(username, item_type, item_id) DO UPDATE SET
                status = excluded.status,
                progress = excluded.progress,
                updated_at = CURRENT_TIMESTAMP
            ''',
            (username.lower(), module_id, new_status, new_prog),
        )
        return True


def list_cyber_labs_for_user(username: str) -> list[dict]:
    labs = list_cyber_labs()
    with connect() as c:
        rows = c.execute(
            "SELECT item_id, status, writeup FROM cyber_user_progress WHERE lower(username) = ? AND item_type = 'lab'",
            (username.lower(),),
        ).fetchall()
    by_id = {r['item_id']: dict(r) for r in rows}
    for lab in labs:
        ov = by_id.get(lab['id'])
        if ov:
            lab['status'] = ov['status']
            lab['writeup'] = ov['writeup']
    return labs


def set_cyber_user_lab_progress(username: str, lab_id: int, status: str | None = None, writeup: str | None = None) -> bool:
    with connect() as c:
        exists = c.execute('SELECT id FROM cyber_labs WHERE id = ?', (lab_id,)).fetchone()
        if not exists:
            return False
        cur_row = c.execute(
            "SELECT status, writeup FROM cyber_user_progress WHERE lower(username) = ? AND item_type = 'lab' AND item_id = ?",
            (username.lower(), lab_id),
        ).fetchone()
        new_status = status if status is not None else (cur_row['status'] if cur_row else 'todo')
        new_writeup = writeup if writeup is not None else (cur_row['writeup'] if cur_row else '')
        c.execute(
            '''
            INSERT INTO cyber_user_progress(username, item_type, item_id, status, writeup)
            VALUES (?, 'lab', ?, ?, ?)
            ON CONFLICT(username, item_type, item_id) DO UPDATE SET
                status = excluded.status,
                writeup = excluded.writeup,
                updated_at = CURRENT_TIMESTAMP
            ''',
            (username.lower(), lab_id, new_status, new_writeup),
        )
        return True


def search_cyber_private_context(query: str, limit: int = 5, owner_username: str = '') -> list[dict]:
    """Retrieve matching items from curriculum + the subscriber's private notes/knowledge/writeups."""
    ensure_cyber_seed_data()
    terms = [t.strip().lower() for t in (query or '').split() if len(t.strip()) >= 2]
    candidates: list[dict] = []
    with connect() as c:
        for r in c.execute('SELECT title, category, description, content, status FROM cyber_modules').fetchall():
            candidates.append({
                'kind': 'module',
                'title': f"[{r['category']}] {r['title']}",
                'text': f"{r['description']}\n{r['content']}".strip(),
            })
        if owner_username:
            k_rows = c.execute(
                "SELECT title, source_type, filename, content FROM cyber_knowledge WHERE owner_username = ? OR owner_username = ''",
                (owner_username,),
            ).fetchall()
            n_rows = c.execute(
                "SELECT title, tag, content FROM cyber_notes WHERE owner_username = ? OR owner_username = ''",
                (owner_username,),
            ).fetchall()
        else:
            k_rows = c.execute('SELECT title, source_type, filename, content FROM cyber_knowledge').fetchall()
            n_rows = c.execute('SELECT title, tag, content FROM cyber_notes').fetchall()

        for r in k_rows:
            candidates.append({
                'kind': 'knowledge',
                'title': f"[{r['source_type']}] {r['title']}" + (f" ({r['filename']})" if r['filename'] else ''),
                'text': r['content'],
            })
        for r in n_rows:
            candidates.append({
                'kind': 'note',
                'title': f"[Note:{r['tag']}] {r['title']}",
                'text': r['content'],
            })
        if owner_username:
            lab_rows = c.execute(
                """
                SELECT l.title, l.category, l.objective, p.writeup
                FROM cyber_user_progress AS p
                JOIN cyber_labs AS l ON l.id = p.item_id
                WHERE lower(p.username) = lower(?)
                  AND p.item_type = 'lab'
                  AND trim(COALESCE(p.writeup, '')) != ''
                """,
                (owner_username,),
            ).fetchall()
        else:
            lab_rows = c.execute(
                "SELECT title, category, objective, writeup FROM cyber_labs WHERE trim(COALESCE(writeup, '')) != ''"
            ).fetchall()
        for r in lab_rows:
            candidates.append({
                'kind': 'lab_writeup',
                'title': f"[Lab:{r['category']}] {r['title']}",
                'text': f"{r['objective']}\n{r['writeup']}".strip(),
            })
    scored = []
    for item in candidates:
        hay = (item['title'] + '\n' + item['text']).lower()
        score = sum(1 for t in terms if t in hay) if terms else 1
        if score > 0 or not terms:
            scored.append((score, item))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[:limit]]





def save_cyber_academy_attempt(
    *,
    attempt_id: str,
    actor_id: str,
    path_id: str,
    module_id: str,
    score_percent: int,
    passed: bool,
    answers: dict,
    feedback: list[dict],
    created_at: str,
) -> None:
    """Persist one learner's graded attempt without storing raw credentials or files."""
    with connect() as c:
        c.execute(
            """
            INSERT INTO cyber_academy_attempts(
                attempt_id, actor_id, path_id, module_id, score_percent,
                passed, answers_json, feedback_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                attempt_id,
                actor_id,
                path_id,
                module_id,
                max(0, min(100, int(score_percent))),
                1 if passed else 0,
                json.dumps(answers, sort_keys=True),
                json.dumps(feedback, ensure_ascii=False, sort_keys=True),
                created_at,
            ),
        )
        c.execute(
            """
            DELETE FROM cyber_academy_attempts
            WHERE actor_id = ? AND id NOT IN (
                SELECT id FROM cyber_academy_attempts
                WHERE actor_id = ? ORDER BY id DESC LIMIT 200
            )
            """,
            (actor_id, actor_id),
        )


def list_cyber_academy_attempts(actor_id: str, limit: int = 50) -> list[dict]:
    """Return only the requesting learner's academy attempts."""
    safe_limit = max(1, min(100, int(limit)))
    with connect() as c:
        rows = c.execute(
            """
            SELECT attempt_id, path_id, module_id, score_percent, passed,
                   feedback_json, created_at
            FROM cyber_academy_attempts
            WHERE actor_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (actor_id, safe_limit),
        ).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        item["passed"] = bool(item["passed"])
        item["feedback"] = json.loads(item.pop("feedback_json"))
        results.append(item)
    return results


def save_cyber_execution_report(*, actor_id: str, result: dict) -> None:
    """Persist a bounded, redacted execution result and its evidence manifest."""
    report = result.get("evidence_report")
    if not isinstance(report, dict):
        raise ValueError("A canonical evidence report is required.")
    job_id = str(result.get("job_id") or "")
    scenario_id = str(result.get("scenario_id") or "")
    evidence_sha256 = str(report.get("evidence_sha256") or "")
    if not job_id or not scenario_id or not evidence_sha256:
        raise ValueError("Execution report identity and digest are required.")
    payload = {
        "evidence_report": report,
        "commands": result.get("commands") or [],
        "execution_note": result.get("execution_note") or "",
    }
    with connect() as c:
        c.execute(
            """
            INSERT INTO cyber_execution_reports(
                job_id, actor_id, scenario_id, target_id, status,
                execution_ok, evidence_sha256, report_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                actor_id,
                scenario_id,
                result.get("target_id"),
                str(result.get("status") or "unknown"),
                1 if result.get("execution_ok") else 0,
                evidence_sha256,
                json.dumps(payload, ensure_ascii=False, sort_keys=True),
                str(result.get("completed_at") or report.get("completed_at") or ""),
            ),
        )
        c.execute(
            """
            DELETE FROM cyber_execution_reports
            WHERE actor_id = ? AND id NOT IN (
                SELECT id FROM cyber_execution_reports
                WHERE actor_id = ? ORDER BY id DESC LIMIT 50
            )
            """,
            (actor_id, actor_id),
        )


def list_cyber_execution_reports(actor_id: str, limit: int = 30) -> list[dict]:
    safe_limit = max(1, min(100, int(limit)))
    with connect() as c:
        rows = c.execute(
            """
            SELECT job_id, scenario_id, target_id, status, execution_ok,
                   evidence_sha256, created_at
            FROM cyber_execution_reports
            WHERE actor_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (actor_id, safe_limit),
        ).fetchall()
    return [
        {
            **dict(row),
            "execution_ok": bool(row["execution_ok"]),
        }
        for row in rows
    ]


def get_cyber_execution_report(actor_id: str, job_id: str) -> dict | None:
    with connect() as c:
        row = c.execute(
            """
            SELECT job_id, scenario_id, target_id, status, execution_ok,
                   evidence_sha256, report_json, created_at
            FROM cyber_execution_reports
            WHERE actor_id = ? AND job_id = ?
            """,
            (actor_id, job_id),
        ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["execution_ok"] = bool(result["execution_ok"])
    payload = json.loads(result.pop("report_json"))
    result.update(payload)
    return result


def has_successful_cyber_scenario(actor_id: str, scenario_id: str) -> bool:
    with connect() as c:
        row = c.execute(
            """
            SELECT 1 FROM cyber_execution_reports
            WHERE actor_id = ? AND scenario_id = ? AND execution_ok = 1
            LIMIT 1
            """,
            (actor_id, scenario_id),
        ).fetchone()
    return row is not None


def create_cyber_incident(
    *,
    incident_id: str,
    actor_id: str,
    title: str,
    severity: str,
    status: str = "open_for_review",
    source_ip: str = "",
    mitre_techniques: list[str] | None = None,
    evidence: dict | None = None,
    analyst_notes: str = "",
    now_iso: str,
) -> dict:
    with connect() as c:
        c.execute(
            """
            INSERT INTO cyber_incidents(
                incident_id, actor_id, title, severity, status,
                source_ip, mitre_json, evidence_json, analyst_notes, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(incident_id) DO UPDATE SET
                title = excluded.title,
                severity = excluded.severity,
                status = excluded.status,
                analyst_notes = excluded.analyst_notes,
                updated_at = excluded.updated_at
            WHERE cyber_incidents.actor_id = excluded.actor_id
            """,
            (
                incident_id,
                actor_id,
                title,
                severity,
                status,
                source_ip,
                json.dumps(mitre_techniques or [], ensure_ascii=False),
                json.dumps(evidence or {}, ensure_ascii=False),
                analyst_notes,
                now_iso,
                now_iso,
            ),
        )
        row = c.execute(
            """
            SELECT incident_id, title, severity, status, source_ip, mitre_json, evidence_json, analyst_notes, created_at, updated_at
            FROM cyber_incidents
            WHERE actor_id = ? AND incident_id = ?
            """,
            (actor_id, incident_id),
        ).fetchone()
    if not row:
        raise ValueError("Incident identifier belongs to another actor.")
    item = dict(row)
    item["mitre_techniques"] = json.loads(item.pop("mitre_json"))
    item["evidence"] = json.loads(item.pop("evidence_json"))
    return item


def list_cyber_incidents(actor_id: str, limit: int = 50) -> list[dict]:
    with connect() as c:
        rows = c.execute(
            """
            SELECT incident_id, title, severity, status, source_ip, mitre_json, evidence_json, analyst_notes, created_at, updated_at
            FROM cyber_incidents
            WHERE actor_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (actor_id, max(1, min(int(limit), 100))),
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        item["mitre_techniques"] = json.loads(item.pop("mitre_json"))
        item["evidence"] = json.loads(item.pop("evidence_json"))
        items.append(item)
    return items


def update_cyber_incident(
    *,
    actor_id: str,
    incident_id: str,
    status: str | None = None,
    analyst_notes: str | None = None,
    now_iso: str,
) -> dict | None:
    with connect() as c:
        row = c.execute(
            "SELECT status, analyst_notes FROM cyber_incidents WHERE actor_id = ? AND incident_id = ?",
            (actor_id, incident_id),
        ).fetchone()
        if not row:
            return None
        new_status = status if status is not None else row["status"]
        new_notes = analyst_notes if analyst_notes is not None else row["analyst_notes"]
        c.execute(
            "UPDATE cyber_incidents SET status = ?, analyst_notes = ?, updated_at = ? WHERE actor_id = ? AND incident_id = ?",
            (new_status, new_notes, now_iso, actor_id, incident_id),
        )
        updated = c.execute(
            """
            SELECT incident_id, title, severity, status, source_ip, mitre_json, evidence_json, analyst_notes, created_at, updated_at
            FROM cyber_incidents
            WHERE actor_id = ? AND incident_id = ?
            """,
            (actor_id, incident_id),
        ).fetchone()
    if not updated:
        return None
    item = dict(updated)
    item["mitre_techniques"] = json.loads(item.pop("mitre_json"))
    item["evidence"] = json.loads(item.pop("evidence_json"))
    return item

